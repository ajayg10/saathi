"""Phase 3 tests: Hindi/English conversation, Bedrock Nova + safety rules, and Exotel."""

import hashlib
import hmac
import json
from typing import Generator
from unittest.mock import MagicMock, patch

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
from app.main import app
from app.shared.providers.voice import ExotelVoiceProvider
from app.modules.saathi.schemas.profile import PreferredLanguage
from app.modules.saathi.schemas.voice_ai import ConversationTurn
from app.modules.saathi.services.bedrock_analyzer import analyze_conversation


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


def _auth_and_profile(client: TestClient) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/dev/register",
        json={
            "email": "voice@example.com",
            "password": "StrongPassword123!",
            "name": "Voice Tester",
            "role": "FAMILY",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    profile = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={
            "name": "Nani Ji",
            "preferred_language": "hi",
            "timezone": "Asia/Kolkata",
            "consent_status": "granted",
        },
    ).json()
    return headers, profile["profile_id"]


def test_hindi_and_english_conversation_and_persistence(client: TestClient) -> None:
    headers, profile_id = _auth_and_profile(client)

    # 1. Hindi greeting
    r1 = client.post(
        "/api/v1/voice/conversation/step",
        json={"language": "hi", "turns": []},
    ).json()
    assert "Namaste! Main Saathi hoon" in r1["assistant_reply"]
    assert r1["raw_audio_stored"] is False

    # 2. Elder replies in Hindi ("Haan main bilkul theek hoon") -> follow-up confirmation
    r2 = client.post(
        "/api/v1/voice/conversation/step",
        json={
            "language": "hi",
            "turns": r1["turns"],
            "latest_user_utterance": "Haan, main bilkul theek hoon",
        },
    ).json()
    assert r2["should_end_call"] is False

    # 3. Elder confirms & simulation persists SAFE outcome to DynamoDB
    r3 = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/simulate-conversation",
        headers=headers,
        json={
            "language": "hi",
            "turns": r2["turns"],
            "latest_user_utterance": "Sab badhiya hai, dhanyavaad",
            "finalize": True,
        },
    ).json()
    assert r3["should_end_call"] is True
    assert r3["final_outcome"] == "SAFE"

    # Dashboard reflects persisted outcome
    dash = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert len(dash["recent_checkins"]) == 1
    assert dash["recent_checkins"][0]["outcome"] == "SAFE"

    # English greeting works
    en = client.post(
        "/api/v1/voice/conversation/step",
        json={"language": "en", "turns": []},
    ).json()
    assert "Hello! I am Saathi" in en["assistant_reply"]


def test_bedrock_nova_validation_and_safety_overrides(monkeypatch) -> None:
    monkeypatch.setenv("BEDROCK_ENABLED", "true")
    get_settings.cache_clear()
    settings = get_settings()

    # Mock Bedrock returning SAFE with low confidence -> safety rule downgrades to UNCERTAIN
    low_conf_payload = {
        "output": {
            "message": {
                "content": [
                    {
                        "text": json.dumps(
                            {
                                "intent": "SAFE",
                                "confidence": 0.4,
                                "distress_indicators": [],
                                "user_requested_help": False,
                                "conversation_summary": "Unclear response.",
                                "recommended_next_step": "Verify with family.",
                            }
                        )
                    }
                ]
            }
        }
    }
    mock_bedrock = MagicMock()
    mock_bedrock.converse.return_value = low_conf_payload

    with patch("app.shared.bedrock.client.boto3.client", return_value=mock_bedrock):
        res, src = analyze_conversation(
            settings,
            [ConversationTurn(speaker="elder", text="hmm maybe")],
            PreferredLanguage.EN,
        )
        assert src == "bedrock_nova"
        assert res.intent.value == "UNCERTAIN"

    # Explicit SOS via DTMF '9' MUST override even if Bedrock returns SAFE
    safe_payload = {
        "output": {
            "message": {
                "content": [
                    {
                        "text": json.dumps(
                            {
                                "intent": "SAFE",
                                "confidence": 0.99,
                                "distress_indicators": [],
                                "user_requested_help": False,
                                "conversation_summary": "Wrongly classified safe.",
                                "recommended_next_step": "None",
                            }
                        )
                    }
                ]
            }
        }
    }
    mock_bedrock.converse.return_value = safe_payload
    with patch("app.shared.bedrock.client.boto3.client", return_value=mock_bedrock):
        sos_res, _ = analyze_conversation(
            settings,
            [ConversationTurn(speaker="elder", text="9", dtmf="9")],
            PreferredLanguage.HI,
        )
        assert sos_res.intent.value == "EMERGENCY"
        assert sos_res.user_requested_help is True

    get_settings.cache_clear()


def test_exotel_provider_and_webhook_signature(client: TestClient, monkeypatch) -> None:
    headers, profile_id = _auth_and_profile(client)

    # Configure Exotel webhook secret
    monkeypatch.setenv("EXOTEL_WEBHOOK_SECRET", "test-webhook-secret")
    get_settings.cache_clear()

    # Test ExotelVoiceProvider outbound call with mocked httpx.post
    provider = ExotelVoiceProvider(
        subdomain="api.exotel.com",
        caller_id="08012345678",
        account_sid="saathi123",
        api_key="key",
        api_token="token",
    )
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"Call": {"Sid": "exotel-sid-999"}}
    mock_resp.raise_for_status.return_value = None

    with patch("app.shared.providers.voice.httpx.post", return_value=mock_resp):
        init_res = provider.initiate_call(
            session_id="sess-1",
            phone_number="+919876543210",
            language="hi",
            elderly_name="Nani Ji",
        )
        assert init_res.provider_call_id == "exotel-sid-999"
        assert init_res.raw_status.value == "INITIATED"

    # Start a session to receive webhook
    client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Son",
            "phone_number": "+919876543210",
            "relationship": "Son",
            "priority": 1,
            "designation": "primary",
            "consent_status": "granted",
        },
    )
    sess = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/start",
        headers=headers,
        json={},
    ).json()

    webhook_body = json.dumps(
        {
            "CustomField": sess["session_id"],
            "CallSid": sess["provider_call_id"],
            "Status": "completed",
            "outcome": "NEEDS_ASSISTANCE",
            "transcript_summary": "Requested medicine reminder help.",
        }
    ).encode("utf-8")

    # Invalid signature rejected
    bad_sig = client.post(
        "/api/v1/voice/exotel/webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Exotel-Signature": "invalid",
        },
    )
    assert bad_sig.status_code == 401

    # Valid HMAC-SHA256 signature accepted
    sig = hmac.new(
        b"test-webhook-secret", webhook_body, hashlib.sha256
    ).hexdigest()
    good_sig = client.post(
        "/api/v1/voice/exotel/webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Exotel-Signature": sig,
        },
    )
    assert good_sig.status_code == 200
    assert good_sig.json()["outcome"] == "NEEDS_ASSISTANCE"
    get_settings.cache_clear()
