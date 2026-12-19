import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws
from moto.dynamodb.responses import DynamoHandler

from app.core.config import Settings, get_settings
from app.db.dynamodb import get_table
from app.main import app
from app.modules.aasra.services import demo, dispatch, intake, triage
from app.modules.aasra.services.cases import get_case, get_shelter, get_van, query_gsi

TABLE = "aasra-test-core"


@pytest.fixture()
def table(monkeypatch):
    for key, value in {"APP_ENV": "development", "AUTH_MODE": "dev", "DYNAMODB_TABLE_NAME": TABLE, "BEDROCK_ENABLED": "false"}.items():
        monkeypatch.setenv(key, value)
    for key in ("DYNAMODB_ENDPOINT_URL", "AASRA_STATE_MACHINE_ARN", "AASRA_MEDIA_BUCKET"):
        monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()
    with mock_aws(), patch("app.modules.aasra.services.dispatch.get_tonight_low", return_value=3.0):
        boto3.client("dynamodb", region_name="ap-south-1").create_table(
            TableName=TABLE, BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK")],
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            GlobalSecondaryIndexes=[{
                "IndexName": "GSI1", "Projection": {"ProjectionType": "ALL"},
                "KeySchema": [{"AttributeName": "GSI1PK", "KeyType": "HASH"}, {"AttributeName": "GSI1SK", "KeyType": "RANGE"}],
            }],
        )
        table = get_table(get_settings())
        demo.seed(table)
        yield table
    get_settings.cache_clear()


def _report(table, key: str) -> dict:
    return intake.create_report(table, get_settings(), idempotency_key=key, lat=28.65, lon=77.23,
                                note="old man, no blanket", language="en", needs=[], photo=None)


def test_same_idempotency_key_returns_same_case(table):
    client = TestClient(app)
    send = lambda: client.post("/api/v1/aasra/reports", data={"lat": "28.65", "lon": "77.23"}, headers={"Idempotency-Key": "same-key-0001"})
    first, second = send(), send()
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert len(query_gsi(table, "AASRA_STATUS#ASSIGNED")) == 1


def test_bed_contention_never_oversells(table):
    table.put_item(Item=demo._shelter_item({"id": "S99", "name": "Shelter 99 (simulated)", "type": "MEN", "capacity": 10, "occupied": 7, "lat": 28.65, "lon": 77.23}))
    for shelter in query_gsi(table, "AASRA_SHELTER"):
        if shelter["shelter_id"] != "S99":
            table.update_item(Key={"PK": shelter["PK"], "SK": "META"}, UpdateExpression="SET available = :z", ExpressionAttributeValues={":z": 0})

    lock, call_action = threading.Lock(), DynamoHandler.call_action

    def atomic_server(self):
        with lock:
            return call_action(self)

    with patch.object(DynamoHandler, "call_action", atomic_server), ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda i: _report(table, f"contention-{i:04d}"), range(20)))

    shelter = get_shelter(table, "S99")
    assigned = [r for r in results if r["status"] == "ASSIGNED"]
    assert int(shelter["held"]) == 3 and int(shelter["available"]) == 0
    assert len(assigned) == 3
    assert len({get_case(table, r["case_id"])["van_id"] for r in assigned}) == 3


def test_ack_timeouts_reassign_then_escalate(table):
    case_id = _report(table, "timeout-key-0001")["case_id"]
    held_before = sum(int(s["held"]) for s in query_gsi(table, "AASRA_SHELTER"))
    expire = lambda: table.update_item(Key={"PK": f"AASRA_CASE#{case_id}", "SK": "META"}, UpdateExpression="SET deadline_at = :z", ExpressionAttributeValues={":z": 0})
    tried = []
    for attempt in (2, 3):
        tried.append(get_case(table, case_id)["van_id"])
        expire()
        dispatch.tick_deadlines(table, get_settings())
        case = get_case(table, case_id)
        assert case["status"] == "ASSIGNED" and int(case["attempt"]) == attempt and case["van_id"] not in tried
        assert get_van(table, tried[-1])["status"] == "FREE"

    expire()
    dispatch.tick_deadlines(table, get_settings())
    case = get_case(table, case_id)
    assert case["status"] == "ESCALATED" and case["escalation_reason"] == "NO_CREW_RESPONSE"
    assert all(v["status"] == "FREE" for v in query_gsi(table, "AASRA_VAN"))
    assert sum(int(s["held"]) for s in query_gsi(table, "AASRA_SHELTER")) == held_before - 1


def test_bedrock_failure_falls_back_to_rules():
    with patch("app.modules.aasra.services.triage.converse_json", side_effect=TimeoutError("bedrock timeout")) as call:
        result = triage.triage(Settings(bedrock_enabled=True), "small child sleeping alone", ["injured"], b"jpeg")
    assert call.called
    assert result["triage_source"] == "rules"
    assert result["cues"] == ["child", "injured_visible"]
