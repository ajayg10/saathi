"""Phase 2 tests for scheduled/manual check-ins, VoiceProvider, idempotency, retries, and cancellation."""

from typing import Generator

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
from app.modules.saathi.handlers.checkin_workflow import (
    increment_attempt_handler,
    record_outcome_task_handler,
    scheduler_trigger_handler,
)
from app.main import app


@pytest.fixture()
def client(monkeypatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("DYNAMODB_TABLE_NAME", "saathi-test-core")
    monkeypatch.delenv("DYNAMODB_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("COGNITO_USER_POOL_ID", raising=False)
    monkeypatch.delenv("CHECKIN_STATE_MACHINE_ARN", raising=False)
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("VOICE_PROVIDER", "mock")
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


def _setup_family_and_profile(
    client: TestClient, *, consent: str = "granted"
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/dev/register",
        json={
            "email": "caregiver@example.com",
            "password": "StrongPassword123!",
            "name": "Caregiver",
            "role": "FAMILY",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    profile = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={
            "name": "Dadi Ji",
            "preferred_language": "hi",
            "timezone": "Asia/Kolkata",
            "consent_status": consent,
        },
    ).json()
    profile_id = profile["profile_id"]
    client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Primary Son",
            "phone_number": "+919876543210",
            "relationship": "Son",
            "priority": 1,
            "designation": "primary",
            "consent_status": "granted",
        },
    )
    return headers, profile_id


def test_manual_checkin_awaits_callback_and_records_outcome(client: TestClient) -> None:
    headers, profile_id = _setup_family_and_profile(client)

    # Start manual check-in
    start_resp = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/start",
        headers=headers,
        json={"idempotency_key": "manual-key-1"},
    )
    assert start_resp.status_code == 201, start_resp.text
    session = start_resp.json()
    session_id = session["session_id"]

    # Initiation NEVER auto-marks SAFE; it awaits callback
    assert session["status"] == "AWAITING_CALLBACK"
    assert session["outcome"] is None
    assert session["provider_call_id"].startswith("mock-call-")

    # Duplicate active check-in on same profile with different key is prevented
    dup_active = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/start",
        headers=headers,
        json={"idempotency_key": "manual-key-2"},
    )
    assert dup_active.status_code == 409

    # Provider callback reports SAFE
    cb_resp = client.post(
        "/api/v1/checkins/callbacks/voice",
        json={
            "session_id": session_id,
            "provider_call_id": session["provider_call_id"],
            "call_status": "COMPLETED",
            "outcome": "SAFE",
            "transcript_summary": "Spoke with Dadi Ji; doing well.",
        },
    )
    assert cb_resp.status_code == 200
    completed = cb_resp.json()
    assert completed["status"] == "COMPLETED"
    assert completed["outcome"] == "SAFE"

    # Execution history is accessible
    detail = client.get(f"/api/v1/checkins/sessions/{session_id}", headers=headers).json()
    assert len(detail["history"]) >= 3

    # Dashboard reflects actual workflow result
    dash = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert len(dash["recent_checkins"]) == 1
    assert dash["recent_checkins"][0]["outcome"] == "SAFE"


def test_scheduled_trigger_idempotency_and_no_response_retries(client: TestClient) -> None:
    headers, profile_id = _setup_family_and_profile(client)
    client.put(
        f"/api/v1/profiles/{profile_id}/checkin-settings",
        headers=headers,
        json={
            "preferred_times": ["09:00"],
            "days_of_week": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
            "language": "hi",
            "enabled": True,
            "max_retries": 1,
            "retry_delay_seconds": 60,
        },
    )

    # First EventBridge Scheduler trigger starts session
    ev1 = scheduler_trigger_handler(
        {
            "profile_id": profile_id,
            "scheduled_time": "09:00",
            "idempotency_key": "sched-slot-0900",
        },
        None,
    )
    assert ev1["status"] == "started"
    session_id = ev1["session_id"]

    # Duplicate EventBridge trigger with same key is ignored idempotently
    ev2 = scheduler_trigger_handler(
        {
            "profile_id": profile_id,
            "scheduled_time": "09:00",
            "idempotency_key": "sched-slot-0900",
        },
        None,
    )
    assert ev2["status"] == "duplicate_ignored"
    assert ev2["session_id"] == session_id

    # Attempt 1 -> NO_ANSWER triggers retry
    cb1 = client.post(
        "/api/v1/checkins/callbacks/voice",
        json={
            "session_id": session_id,
            "provider_call_id": "mock-call-1",
            "call_status": "NO_ANSWER",
        },
    ).json()
    assert cb1["status"] == "RETRY_SCHEDULED"
    assert cb1["attempt"] == 2

    # Attempt 2 (retry exhausted) -> NO_RESPONSE recorded
    cb2 = client.post(
        "/api/v1/checkins/callbacks/voice",
        json={
            "session_id": session_id,
            "provider_call_id": "mock-call-2",
            "call_status": "NO_ANSWER",
        },
    ).json()
    assert cb2["status"] == "COMPLETED"
    assert cb2["outcome"] == "NO_RESPONSE"

    # Step Functions helper handlers work cleanly
    assert increment_attempt_handler({"attempt": 1}, None)["attempt"] == 2
    rec = record_outcome_task_handler(
        {"session_id": session_id, "outcome": "NO_RESPONSE"}, None
    )
    assert rec["outcome"] == "NO_RESPONSE"


def test_consent_guard_and_cancellation(client: TestClient) -> None:
    headers, no_consent_id = _setup_family_and_profile(client, consent="pending")
    denied = client.post(
        f"/api/v1/profiles/{no_consent_id}/checkins/start",
        headers=headers,
        json={},
    )
    assert denied.status_code == 403

    # Grant consent, start, and cancel
    client.patch(
        f"/api/v1/profiles/{no_consent_id}",
        headers=headers,
        json={"consent_status": "granted"},
    )
    started = client.post(
        f"/api/v1/profiles/{no_consent_id}/checkins/start",
        headers=headers,
        json={},
    ).json()
    cancelled = client.post(
        f"/api/v1/checkins/sessions/{started['session_id']}/cancel",
        headers=headers,
    ).json()
    assert cancelled["status"] == "CANCELLED"
    assert cancelled["cancelled_at"] is not None
