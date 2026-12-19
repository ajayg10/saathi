"""Phase 5 tests: Real-time WebSocket authorization, live updates, analytics, and WS Lambdas."""

from typing import Generator

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.shared.realtime.realtime_service import publish_realtime_event
from app.shared.realtime.websocket import connect_handler, default_handler, disconnect_handler
from app.main import app


@pytest.fixture()
def client(monkeypatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("DYNAMODB_TABLE_NAME", "saathi-test-core")
    monkeypatch.delenv("DYNAMODB_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("COGNITO_USER_POOL_ID", raising=False)
    monkeypatch.delenv("CHECKIN_STATE_MACHINE_ARN", raising=False)
    monkeypatch.delenv("EMERGENCY_STATE_MACHINE_ARN", raising=False)
    monkeypatch.delenv("WEBSOCKET_API_ENDPOINT", raising=False)
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("VOICE_PROVIDER", "mock")
    monkeypatch.setenv("MESSAGING_PROVIDER", "mock")
    monkeypatch.setenv("BEDROCK_ENABLED", "false")
    get_settings.cache_clear()

    with mock_aws():
        ddb = boto3.client("dynamodb", region_name="ap-south-1")
        ddb.create_table(
            TableName="saathi-test-core",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )
        with TestClient(app) as test_client:
            yield test_client

    get_settings.cache_clear()


def _register(client: TestClient, email: str, name: str) -> str:
    resp = client.post(
        "/api/v1/auth/dev/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "name": name,
            "role": "FAMILY",
        },
    )
    return resp.json()["access_token"]


def test_websocket_rejects_unauthorized_and_streams_authorized_events(
    client: TestClient,
) -> None:
    # Unauthenticated WebSocket connection rejected
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/dashboard"):
            pass

    token_a = _register(client, "rt_a@example.com", "Family A")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    profile_id = client.post(
        "/api/v1/profiles",
        headers=headers_a,
        json={"name": "Kaka Ji", "preferred_language": "hi", "consent_status": "granted"},
    ).json()["profile_id"]
    client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers_a,
        json={
            "name": "Son",
            "phone_number": "+919876543210",
            "relationship": "Son",
            "priority": 1,
            "designation": "primary",
            "consent_status": "granted",
        },
    )

    with client.websocket_connect(f"/api/v1/ws/dashboard?token={token_a}") as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "CONNECTED"

        # Trigger SOS -> live INCIDENT_UPDATED event pushed over WebSocket
        inc = client.post(
            f"/api/v1/profiles/{profile_id}/incidents/sos",
            headers=headers_a,
            json={"reason": "Live WS test"},
        ).json()

        ev1 = ws.receive_json()
        assert ev1["event_type"] == "INCIDENT_UPDATED"
        assert ev1["entity_id"] == inc["incident_id"]

        # Acknowledge -> live INCIDENT_UPDATED event pushed
        client.post(
            f"/api/v1/incidents/{inc['incident_id']}/acknowledge",
            headers=headers_a,
            json={"note": "Acked live"},
        )
        ev2 = ws.receive_json()
        assert ev2["event_type"] == "INCIDENT_UPDATED"
        assert ev2["detail"]["state"] == "ACKNOWLEDGED"

        admin_token = client.post(
            "/api/v1/auth/dev/register",
            json={"email": "rt_admin@example.com", "password": "StrongPassword123!", "name": "Coordinator", "role": "ADMIN"},
        ).json()["access_token"]
        with client.websocket_connect(f"/api/v1/ws/dashboard?token={admin_token}") as admin_ws:
            admin_ws.receive_json()
            publish_realtime_event(get_settings(), owner_id="aasra", event_type="AASRA_CASE_UPDATED", entity_id="case-1")
            assert admin_ws.receive_json()["event_type"] == "AASRA_CASE_UPDATED"
            client.post(f"/api/v1/incidents/{inc['incident_id']}/resolve", headers=headers_a, json={"resolution_note": "Done"})
            assert ws.receive_json()["detail"]["state"] == "RESOLVED"


def test_dashboard_analytics_and_ws_lambda_handlers(client: TestClient) -> None:
    token = _register(client, "analytics@example.com", "Analytics Family")
    headers = {"Authorization": f"Bearer {token}"}
    profile_id = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={"name": "Baa Ji", "preferred_language": "hi", "consent_status": "granted"},
    ).json()["profile_id"]
    client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Daughter",
            "phone_number": "+919811122233",
            "relationship": "Daughter",
            "priority": 1,
            "designation": "primary",
            "consent_status": "granted",
        },
    )

    # Complete 1 SAFE check-in
    s1 = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/start", headers=headers, json={}
    ).json()
    client.post(
        "/api/v1/checkins/callbacks/voice",
        json={
            "session_id": s1["session_id"],
            "provider_call_id": s1["provider_call_id"],
            "call_status": "COMPLETED",
            "outcome": "SAFE",
        },
    )

    # Trigger and acknowledge 1 SOS incident
    inc = client.post(
        f"/api/v1/profiles/{profile_id}/incidents/sos",
        headers=headers,
        json={"reason": "Analytics test"},
    ).json()
    client.post(
        f"/api/v1/incidents/{inc['incident_id']}/acknowledge",
        headers=headers,
        json={},
    )

    dash = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert dash["metrics"]["total_profiles"] == 1
    assert dash["metrics"]["successful_checkins"] == 1
    assert dash["metrics"]["pending_acknowledgements"] == 0
    assert dash["analytics"]["completion_rate_percent"] == 100.0
    assert dash["analytics"]["average_acknowledgement_seconds"] is not None
    assert dash["profile_cards"][0]["current_safety_status"] == "ACKNOWLEDGED"

    # Test API Gateway WebSocket Lambda handlers
    unauth = connect_handler(
        {"requestContext": {"connectionId": "c-1"}, "queryStringParameters": {}},
        None,
    )
    assert unauth["statusCode"] == 401

    auth_res = connect_handler(
        {
            "requestContext": {"connectionId": "c-2"},
            "queryStringParameters": {"token": token},
        },
        None,
    )
    assert auth_res["statusCode"] == 200
    assert default_handler({"requestContext": {"connectionId": "c-2"}}, None)["statusCode"] == 200
    assert disconnect_handler({"requestContext": {"connectionId": "c-2"}}, None)["statusCode"] == 200
