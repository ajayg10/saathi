import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable, List, Optional

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from app.core.config import Settings
from app.shared.realtime.realtime_service import publish_realtime_event

FEED_OWNER = "aasra"
ACTIVE = ("RECEIVED", "TRIAGED", "ASSIGNED", "ACCEPTED", "PICKED_UP", "NO_CAPACITY", "NO_VAN", "ESCALATED", "DECLINED", "RECHECK_DUE")
CLOSED = ("SHELTERED", "NOT_FOUND", "CLOSED")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def epoch() -> int:
    return int(time.time())


def dec(value: Optional[float]) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


def plain(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


def case_key(case_id: str) -> dict:
    return {"PK": f"AASRA_CASE#{case_id}", "SK": "META"}


def queue_sk(priority: int, created_at: str) -> str:
    return f"{100 - int(priority):03d}#{created_at}"


def get_case(table, case_id: str) -> dict:
    item = table.get_item(Key=case_key(case_id)).get("Item")
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found.")
    return item


def update_case(table, case: dict, expect: Optional[Iterable[str]] = None, **fields) -> dict:
    if "status" in fields:
        fields["GSI1PK"] = f"AASRA_STATUS#{fields['status']}"
    if "priority" in fields:
        fields["GSI1SK"] = queue_sk(fields["priority"], case["created_at"])
    fields["updated_at"] = now_iso()
    names = {f"#{k}": k for k in fields}
    values = {f":{k}": v for k, v in fields.items()}
    params = {
        "Key": case_key(case["case_id"]),
        "UpdateExpression": "SET " + ", ".join(f"#{k} = :{k}" for k in fields),
        "ExpressionAttributeNames": names,
        "ExpressionAttributeValues": values,
        "ReturnValues": "ALL_NEW",
    }
    if expect:
        expected = list(expect)
        names["#status"] = "status"
        values.update({f":exp{i}": s for i, s in enumerate(expected)})
        params["ConditionExpression"] = "#status IN (" + ", ".join(f":exp{i}" for i in range(len(expected))) + ")"
    try:
        return table.update_item(**params)["Attributes"]
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(status.HTTP_409_CONFLICT, "Case has moved on; refresh and try again.")
        raise


def add_event(table, settings: Settings, case: dict, event_type: str, message: str) -> None:
    ts = now_iso()
    table.put_item(Item={
        "PK": f"AASRA_CASE#{case['case_id']}", "SK": f"EVT#{ts}#{event_type}",
        "type": event_type, "message": message, "at": ts,
    })
    publish_realtime_event(
        settings, owner_id=FEED_OWNER, event_type="AASRA_CASE_UPDATED", entity_id=case["case_id"],
        detail={"status": case.get("status"), "priority": case.get("priority"), "event": event_type, "message": message},
    )


def list_events(table, case_id: str) -> List[dict]:
    resp = table.query(KeyConditionExpression=Key("PK").eq(f"AASRA_CASE#{case_id}") & Key("SK").begins_with("EVT#"))
    return [{"type": e["type"], "message": e["message"], "at": e["at"]} for e in resp["Items"]]


def query_gsi(table, pk: str) -> List[dict]:
    items, kwargs = [], {"IndexName": "GSI1", "KeyConditionExpression": Key("GSI1PK").eq(pk)}
    while True:
        resp = table.query(**kwargs)
        items += resp["Items"]
        if "LastEvaluatedKey" not in resp:
            return items
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def cases_with_status(table, statuses: Iterable[str]) -> List[dict]:
    return [c for s in statuses for c in query_gsi(table, f"AASRA_STATUS#{s}")]


def get_shelter(table, shelter_id: str) -> Optional[dict]:
    return table.get_item(Key={"PK": f"SHELTER#{shelter_id}", "SK": "META"}).get("Item")


def get_van(table, van_id: str) -> Optional[dict]:
    return table.get_item(Key={"PK": f"VAN#{van_id}", "SK": "META"}).get("Item")
