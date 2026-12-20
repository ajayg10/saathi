from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.dynamodb import get_table
from tests.test_phase4_emergency import _setup_profile_with_two_contacts, client  # noqa: F401

COLD_HI = "मुझे बहुत ठंड लग रही है, हीटर खराब है"


def _simulate(client: TestClient, headers: dict, profile_id: str, text: str) -> dict:
    greeting = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/simulate-conversation", headers=headers, json={"language": "hi", "turns": []}
    ).json()
    res = client.post(
        f"/api/v1/profiles/{profile_id}/checkins/simulate-conversation",
        headers=headers,
        json={"language": "hi", "turns": greeting["turns"], "latest_user_utterance": text},
    )
    assert res.status_code == 200, res.text
    return res.json()


def _enable_schedule(client: TestClient, headers: dict, profile_id: str) -> None:
    client.put(
        f"/api/v1/profiles/{profile_id}/checkin-settings",
        headers=headers,
        json={"preferred_times": ["09:00"], "days_of_week": ["mon"], "language": "hi", "enabled": True, "max_retries": 0, "retry_delay_seconds": 30},
    )


def test_transcribe_detects_language(client: TestClient, monkeypatch) -> None:
    headers, _ = _setup_profile_with_two_contacts(client)
    monkeypatch.setenv("BROWSER_VOICE_ENABLED", "true")
    monkeypatch.setenv("VOICE_TEMP_BUCKET", "voice-tmp-test")
    get_settings.cache_clear()
    transcribe = MagicMock()
    transcribe.get_transcription_job.return_value = {
        "TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED", "LanguageCode": "hi-IN", "Transcript": {"TranscriptFileUri": "https://x"}}
    }
    clients = {"s3": MagicMock(), "transcribe": transcribe}
    body = MagicMock()
    body.json.return_value = {"results": {"transcripts": [{"transcript": COLD_HI}]}}
    with patch("app.modules.saathi.api.speech.boto3.client", side_effect=lambda name, **_: clients[name]), patch(
        "app.modules.saathi.api.speech.httpx.get", return_value=body
    ):
        res = client.post(
            "/api/v1/voice/transcribe",
            headers=headers,
            data={"language": "en"},
            files={"audio": ("reply.webm", b"audio", "audio/webm")},
        )
    assert res.json() == {"text": COLD_HI, "language": "hi"}
    job = transcribe.start_transcription_job.call_args.kwargs
    assert job["IdentifyLanguage"] is True and job["LanguageOptions"] == ["hi-IN", "en-IN"]
    assert "LanguageCode" not in job


def test_needs_assistance_escalates_to_primary_and_simulations_never_409(client: TestClient) -> None:
    headers, profile_id = _setup_profile_with_two_contacts(client)
    _enable_schedule(client, headers, profile_id)
    stuck = client.post(f"/api/v1/profiles/{profile_id}/checkins/start", headers=headers, json={}).json()
    assert stuck["status"] == "AWAITING_CALLBACK"

    first = _simulate(client, headers, profile_id, COLD_HI)
    assert first["should_end_call"] is True and first["final_outcome"] == "NEEDS_ASSISTANCE"
    assert first["assistant_reply"].startswith("मैं समझ सकती हूँ")
    assert not any(c.isascii() and c.isalpha() for c in first["assistant_reply"])

    incidents = client.get("/api/v1/incidents", headers=headers).json()["items"]
    assert len(incidents) == 1
    assert incidents[0]["trigger_type"] == "CHECKIN_NEEDS_ASSISTANCE"
    assert incidents[0]["contact_attempts"][0]["contact_phone"] == "+919876543210"

    assert _simulate(client, headers, profile_id, COLD_HI)["should_end_call"] is True
    sessions = client.get(f"/api/v1/profiles/{profile_id}/checkins/sessions", headers=headers).json()["items"]
    simulated = [s for s in sessions if s["provider_name"] == "browser_simulation"]
    assert len(simulated) == 2 and all(s["status"] == "COMPLETED" for s in simulated)
    assert all(s["target_phone"] == "+919876543210" for s in sessions)


def test_stale_session_expires_instead_of_blocking(client: TestClient) -> None:
    headers, profile_id = _setup_profile_with_two_contacts(client)
    _enable_schedule(client, headers, profile_id)
    old = client.post(f"/api/v1/profiles/{profile_id}/checkins/start", headers=headers, json={}).json()
    assert client.post(f"/api/v1/profiles/{profile_id}/checkins/start", headers=headers, json={}).status_code == 409

    table = get_table(get_settings())
    item = next(i for i in table.scan()["Items"] if i.get("session_id") == old["session_id"] and i.get("entity_type") == "CHECKIN_SESSION")
    item["updated_at"] = (datetime.now(timezone.utc) - timedelta(minutes=11)).isoformat()
    table.put_item(Item=item)

    assert client.post(f"/api/v1/profiles/{profile_id}/checkins/start", headers=headers, json={}).status_code in (200, 201)
    detail = client.get(f"/api/v1/checkins/sessions/{old["session_id"]}", headers=headers).json()
    assert detail["session"]["status"] == "EXPIRED"
