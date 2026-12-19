import json
import secrets
from pathlib import Path
from typing import List

from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from app.modules.aasra.services.cases import dec, get_van

SEED_DIR = Path(__file__).resolve().parents[1] / "seed"
CASE_PREFIXES = ("AASRA_CASE#", "AASRA_REPORTER#", "AASRA_TOKEN#", "IDEMP#AASRA#")


def _load(name: str) -> List[dict]:
    return json.loads((SEED_DIR / name).read_text(encoding="utf-8"))


def _shelter_item(s: dict) -> dict:
    return {
        "PK": f"SHELTER#{s['id']}", "SK": "META", "GSI1PK": "AASRA_SHELTER", "GSI1SK": s["id"],
        "entity_type": "SHELTER", "shelter_id": s["id"], "name": s["name"], "type": s["type"],
        "capacity": s["capacity"], "occupied": s["occupied"], "held": 0, "available": s["capacity"] - s["occupied"],
        "lat": dec(s["lat"]), "lon": dec(s["lon"]), "simulated": True,
    }


def seed(table) -> List[dict]:
    for shelter in _load("shelters.json"):
        try:
            table.put_item(Item=_shelter_item(shelter), ConditionExpression="attribute_not_exists(PK)")
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
    vans = []
    for v in _load("vans.json"):
        van = get_van(table, v["id"])
        if not van:
            van = {
                "PK": f"VAN#{v['id']}", "SK": "META", "GSI1PK": "AASRA_VAN", "GSI1SK": v["id"],
                "entity_type": "VAN", "van_id": v["id"], "name": v["name"], "status": "FREE",
                "lat": dec(v["lat"]), "lon": dec(v["lon"]), "current_case_id": None,
                "crew_token": secrets.token_urlsafe(18), "simulated": True,
            }
            table.put_item(Item=van)
            table.put_item(Item={"PK": f"AASRA_CREW#{van['crew_token']}", "SK": "META", "van_id": v["id"]})
        vans.append({"van_id": van["van_id"], "name": van["name"], "crew_token": van["crew_token"]})
    return vans


def reset(table) -> List[dict]:
    condition = Attr("SK").begins_with("HOLD#")
    for prefix in CASE_PREFIXES:
        condition = condition | Attr("PK").begins_with(prefix)
    kwargs = {"FilterExpression": condition, "ProjectionExpression": "PK, SK"}
    with table.batch_writer() as batch:
        while True:
            resp = table.scan(**kwargs)
            for item in resp["Items"]:
                batch.delete_item(Key={"PK": item["PK"], "SK": item["SK"]})
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
    for shelter in _load("shelters.json"):
        table.put_item(Item=_shelter_item(shelter))
    for v in _load("vans.json"):
        if get_van(table, v["id"]):
            table.update_item(
                Key={"PK": f"VAN#{v['id']}", "SK": "META"},
                UpdateExpression="SET #s = :free, current_case_id = :none, lat = :lat, lon = :lon",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":free": "FREE", ":none": None, ":lat": dec(v["lat"]), ":lon": dec(v["lon"])},
            )
    return seed(table)
