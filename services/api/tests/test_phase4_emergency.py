"""Phase 4 tests: Emergency SOS, escalation, ack/resolve, timeline, and provider failure."""

from typing import Generator
from unittest.mock import patch

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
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


def _setup_profile_with_two_contacts(
    client: TestClient,
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/dev/register",
        json={
            "email": "sosfamily@example.com",
            "password": "StrongPassword123!",
            "name": "SOS Family",
            "role": "FAMILY",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    profile_id = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={
            "name": "Dada Ji",
            "preferred_language": "hi",
            "timezone": "Asia/Kolkata",
            "consent_status": "granted",
        },
    ).json()["profile_id"]

    # Priority 1 (approved)
    client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Arjun",
            "phone_number": "+919876543210",
            "relationship": "Son",
            "priority": 1,
            "designation": "primary",
            "consent_status": "granted",
            "is_active": True,
        },
    )
    # Priority 2 (approved)
    client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Priya",
            "phone_number": "+919811122233",
            "relationship": "Daughter",
            "priority": 2,
            "designation": "secondary",
            "consent_status": "granted",
            "is_active": True,
        },
    )
    return headers, profile_id


def test_explicit_sos_escalation_acknowledge_and_resolve(client: TestClient) -> None:
    headers, profile_id = _setup_profile_with_two_contacts(client)

    # 1. Explicit SOS creates one incident and contacts Priority 1
    sos1 = client.post(
        f"/api/v1/profiles/{profile_id}/incidents/sos",
        headers=headers,
        json={"reason": "Elder pressed SOS button", "idempotency_key": "sos-1"},
    )
    assert sos1.status_code == 201, sos1.text
    inc = sos1.json()
    incident_id = inc["incident_id"]
    assert inc["state"] == "CONTACTING_PRIMARY"
    assert len(inc["contact_attempts"]) == 1
    assert inc["contact_attempts"][0]["contact_name"] == "Arjun"
    assert inc["contact_attempts"][0]["messaging_delivered"] is True

    # Duplicate SOS returns same incident idempotently
    sos2 = client.post(
        f"/api/v1/profiles/{profile_id}/incidents/sos",
        headers=headers,
        json={"reason": "Elder pressed SOS button", "idempotency_key": "sos-1"},
    )
    assert sos2.json()["incident_id"] == incident_id

    # 2. Cannot resolve an unacknowledged incident
    bad_resolve = client.post(
        f"/api/v1/incidents/{incident_id}/resolve",
        headers=headers,
        json={"resolution_note": "Trying early resolve"},
    )
    assert bad_resolve.status_code == 409

    # 3. No acknowledgement -> escalates to secondary contact (Priya)
    esc = client.post(
        f"/api/v1/incidents/{incident_id}/escalate", headers=headers
    )
    assert esc.status_code == 200
    esc_data = esc.json()
    assert esc_data["state"] == "CONTACTING_SECONDARY"
    assert len(esc_data["contact_attempts"]) == 2
    assert esc_data["contact_attempts"][1]["contact_name"] == "Priya"

    # 4. Acknowledgement stops workflow
    ack = client.post(
        f"/api/v1/incidents/{incident_id}/acknowledge",
        headers=headers,
        json={"note": "Priya is calling Dada Ji now"},
    )
    assert ack.status_code == 200
    assert ack.json()["state"] == "ACKNOWLEDGED"

    # Further escalation does nothing once acknowledged
    esc_after_ack = client.post(
        f"/api/v1/incidents/{incident_id}/escalate", headers=headers
    ).json()
    assert esc_after_ack["state"] == "ACKNOWLEDGED"
    assert len(esc_after_ack["contact_attempts"]) == 2

    # 5. Now resolve succeeds
    res = client.post(
        f"/api/v1/incidents/{incident_id}/resolve",
        headers=headers,
        json={"resolution_note": "Confirmed safe at home"},
    )
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["state"] == "RESOLVED"
    assert len(res_data["timeline"]) >= 5


def test_provider_failure_creates_manual_review_state(client: TestClient) -> None:
    headers, profile_id = _setup_profile_with_two_contacts(client)

    with (
        patch(
            "app.shared.providers.voice.MockVoiceProvider.initiate_call",
            side_effect=RuntimeError("Voice provider outage"),
        ),
        patch(
            "app.shared.providers.messaging.MockMessagingProvider.send_emergency_alert",
            side_effect=RuntimeError("Messaging provider outage"),
        ),
    ):
        resp = client.post(
            f"/api/v1/profiles/{profile_id}/incidents/sos",
            headers=headers,
            json={"reason": "Provider failure test"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["state"] == "FAILED_REQUIRING_MANUAL_REVIEW"
        assert data["contact_attempts"][0]["error"] is not None
        assert any(
            ev["state"] == "FAILED_REQUIRING_MANUAL_REVIEW"
            for ev in data["timeline"]
        )


def test_no_response_checkin_auto_triggers_incident(client: TestClient) -> None:
    headers, profile_id = _setup_profile_with_two_contacts(client)
    client.put(
        f"/api/v1/profiles/{profile_id}/checkin-settings",
        headers=headers,
        json={
            "preferred_times": ["09:00"],
            "days_of_week": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
            "language": "hi",
            "enabled": True,
            "max_retries": 0,
            "retry_delay_seconds": 30,
        },
    )

    sess = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/start",
        headers=headers,
        json={},
    ).json()

    # NO_ANSWER with max_retries=0 -> NO_RESPONSE -> auto-creates incident
    client.post(
        "/api/v1/checkins/callbacks/voice",
        json={
            "session_id": sess["session_id"],
            "provider_call_id": sess["provider_call_id"],
            "call_status": "NO_ANSWER",
        },
    )

    incidents = client.get("/api/v1/incidents", headers=headers).json()
    assert incidents["count"] == 1
    assert incidents["items"][0]["trigger_type"] == "NO_RESPONSE_ESCALATION"
    assert incidents["items"][0]["state"] == "CONTACTING_PRIMARY"


def test_twilio_call_and_press_one_acknowledges(client: TestClient, monkeypatch) -> None:
    import base64
    import hashlib
    import hmac
    from unittest.mock import MagicMock

    for key, value in {"VOICE_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": "ACtest", "TWILIO_AUTH_TOKEN": "test-token",
                       "TWILIO_FROM_NUMBER": "+15005550006", "PUBLIC_API_BASE_URL": "https://tunnel.test"}.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    headers, profile_id = _setup_profile_with_two_contacts(client)
    twilio_reply = MagicMock(json=lambda: {"sid": "CAtest"}, is_error=False)
    with patch("app.shared.providers.voice.httpx.post", return_value=twilio_reply) as call:
        inc = client.post(f"/api/v1/profiles/{profile_id}/incidents/sos", headers=headers, json={"reason": "Twilio test"}).json()
    assert call.call_args.kwargs["data"]["Url"].startswith("https://tunnel.test/api/v1/voice/twilio/twiml/")
    assert any(e["action"] == "CALL_PLACED" for e in inc["timeline"])

    def signed(path: str, form: dict) -> dict:
        payload = "https://tunnel.test" + path + "".join(f"{k}{v}" for k, v in sorted(form.items()))
        return {"X-Twilio-Signature": base64.b64encode(hmac.new(b"test-token", payload.encode(), hashlib.sha1).digest()).decode()}

    query = f"/{inc['incident_id']}/x/forged-proof"
    form = {"CallSid": "CAtest", "Digits": "1"}
    assert "Press 1" in client.post("/api/v1/voice/twilio/twiml" + query, data={"CallSid": "CAtest"}, headers=signed("/api/v1/voice/twilio/twiml" + query, {"CallSid": "CAtest"})).text
    assert client.post("/api/v1/voice/twilio/gather" + query, data=form, headers={"X-Twilio-Signature": "forged"}).status_code == 403
    assert client.post("/api/v1/voice/twilio/gather" + query, data=form, headers=signed("/api/v1/voice/twilio/gather" + query, form)).status_code == 200
    assert client.get(f"/api/v1/incidents/{inc['incident_id']}", headers=headers).json()["state"] == "ACKNOWLEDGED"
