"""VoiceProvider abstraction with MockVoiceProvider and ExotelVoiceProvider."""

import base64
import hashlib
import hmac
import logging
import os
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from urllib.parse import urlsplit, urlunsplit
from xml.sax.saxutils import escape

import httpx
from pydantic import BaseModel

logger = logging.getLogger("saathi.voice")


class VoiceCallStatus(str, Enum):
    """Lifecycle states reported by a voice provider."""

    INITIATED = "INITIATED"
    RINGING = "RINGING"
    ANSWERED = "ANSWERED"
    COMPLETED = "COMPLETED"
    NO_ANSWER = "NO_ANSWER"
    BUSY = "BUSY"
    FAILED = "FAILED"


class CheckinOutcome(str, Enum):
    """Final safety check-in outcomes."""

    SAFE = "SAFE"
    NEEDS_ASSISTANCE = "NEEDS_ASSISTANCE"
    EMERGENCY = "EMERGENCY"
    NO_RESPONSE = "NO_RESPONSE"
    UNCERTAIN = "UNCERTAIN"


class VoiceCallInitiationResult(BaseModel):
    """Result of initiating an outbound call (does NOT imply check-in success)."""

    provider_name: str
    provider_call_id: str
    raw_status: VoiceCallStatus
    initiated_at_utc: datetime


class VoiceCallCallbackPayload(BaseModel):
    """Normalized callback payload from a voice provider webhook."""

    session_id: str
    provider_call_id: str
    call_status: VoiceCallStatus
    outcome: Optional[CheckinOutcome] = None
    transcript_summary: Optional[str] = None
    duration_seconds: Optional[int] = None


class VoiceProvider(ABC):
    """Abstract interface for outbound voice check-in providers."""

    name: str

    @abstractmethod
    def initiate_call(
        self,
        *,
        session_id: str,
        phone_number: str,
        language: str,
        elderly_name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> VoiceCallInitiationResult:
        """Place an outbound call and return initiation metadata.

        Implementations MUST NOT mark the check-in as SAFE or COMPLETED upon
        initiation; completion is determined asynchronously by provider callback
        and conversation outcome.
        """

    @abstractmethod
    def parse_callback(self, payload: Dict[str, Any]) -> VoiceCallCallbackPayload:
        """Normalize provider-specific webhook payload into VoiceCallCallbackPayload."""


class MockVoiceProvider(VoiceProvider):
    """Development voice provider that initiates calls without auto-completing them."""

    name = "mock"

    def initiate_call(
        self,
        *,
        session_id: str,
        phone_number: str,
        language: str,
        elderly_name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> VoiceCallInitiationResult:
        call_id = f"mock-call-{uuid.uuid4()}"
        logger.info(
            "MockVoiceProvider initiated outbound call (awaiting callback)",
            extra={
                "session_id": session_id,
                "provider_call_id": call_id,
                "language": language,
            },
        )
        return VoiceCallInitiationResult(
            provider_name=self.name,
            provider_call_id=call_id,
            raw_status=VoiceCallStatus.INITIATED,
            initiated_at_utc=datetime.now(timezone.utc),
        )

    def parse_callback(self, payload: Dict[str, Any]) -> VoiceCallCallbackPayload:
        return VoiceCallCallbackPayload(**payload)


class ExotelVoiceProvider(VoiceProvider):
    """Exotel Connect Voice AI API provider."""

    name = "exotel"

    def __init__(
        self,
        *,
        subdomain: Optional[str] = None,
        caller_id: Optional[str] = None,
        account_sid: Optional[str] = None,
        api_key: Optional[str] = None,
        api_token: Optional[str] = None,
        voice_bridge_ws_url: Optional[str] = None,
    ) -> None:
        self.subdomain = subdomain or os.getenv("EXOTEL_SUBDOMAIN")
        self.caller_id = caller_id or os.getenv("EXOTEL_CALLER_ID")
        self.account_sid = account_sid or os.getenv("EXOTEL_ACCOUNT_SID")
        self.api_key = api_key or os.getenv("EXOTEL_API_KEY")
        self.api_token = api_token or os.getenv("EXOTEL_API_TOKEN")
        self.voice_bridge_ws_url = voice_bridge_ws_url or os.getenv("VOICE_BRIDGE_WS_URL")

    @property
    def is_configured(self) -> bool:
        return all(
            [
                self.subdomain,
                self.caller_id,
                self.account_sid,
                self.api_key,
                self.api_token,
            ]
        )

    def initiate_call(
        self,
        *,
        session_id: str,
        phone_number: str,
        language: str,
        elderly_name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> VoiceCallInitiationResult:
        if not self.is_configured:
            raise RuntimeError(
                "ExotelVoiceProvider credentials are not configured. "
                "Set EXOTEL_SUBDOMAIN, EXOTEL_ACCOUNT_SID, EXOTEL_CALLER_ID, EXOTEL_API_KEY, and EXOTEL_API_TOKEN."
            )

        url = f"https://{self.subdomain}/v1/Accounts/{self.account_sid}/Calls/connect.json"
        form_data: Dict[str, Any] = {
            "From": phone_number,
            "CallerId": self.caller_id,
            "CustomField": session_id,
            "StatusCallbackEvents[0]": "terminal",
        }
        if metadata and metadata.get("status_callback_url"):
            form_data["StatusCallback"] = metadata["status_callback_url"]
        if self.voice_bridge_ws_url:
            form_data["Url"] = self.voice_bridge_ws_url

        response = httpx.post(
            url,
            data=form_data,
            auth=(self.api_key or "", self.api_token or ""),
            timeout=15.0,
        )
        response.raise_for_status()
        body = response.json()
        call_sid = str(body.get("Call", {}).get("Sid") or f"exotel-{uuid.uuid4()}")

        logger.info(
            "ExotelVoiceProvider initiated outbound call (awaiting callback)",
            extra={"session_id": session_id, "provider_call_id": call_sid},
        )
        return VoiceCallInitiationResult(
            provider_name=self.name,
            provider_call_id=call_sid,
            raw_status=VoiceCallStatus.INITIATED,
            initiated_at_utc=datetime.now(timezone.utc),
        )

    def parse_callback(self, payload: Dict[str, Any]) -> VoiceCallCallbackPayload:
        status_map = {
            "completed": VoiceCallStatus.COMPLETED,
            "answered": VoiceCallStatus.ANSWERED,
            "in-progress": VoiceCallStatus.ANSWERED,
            "ringing": VoiceCallStatus.RINGING,
            "no-answer": VoiceCallStatus.NO_ANSWER,
            "busy": VoiceCallStatus.BUSY,
            "failed": VoiceCallStatus.FAILED,
        }
        raw_status = str(
            payload.get("Status", payload.get("call_status", "failed"))
        ).lower()
        mapped_status = status_map.get(raw_status, VoiceCallStatus.FAILED)

        return VoiceCallCallbackPayload(
            session_id=str(payload.get("CustomField") or payload.get("session_id") or ""),
            provider_call_id=str(
                payload.get("CallSid", payload.get("provider_call_id", ""))
            ),
            call_status=mapped_status,
            outcome=payload.get("outcome"),
            transcript_summary=payload.get("transcript_summary"),
            duration_seconds=payload.get("ConversationDuration")
            or payload.get("duration_seconds"),
        )


def verify_webhook_signature(
    raw_body: bytes, signature_header: Optional[str], secret: Optional[str]
) -> bool:
    """Verify HMAC-SHA256 webhook signature when EXOTEL_WEBHOOK_SECRET is configured."""
    if not secret:
        return True
    if not signature_header:
        return False
    expected = hmac.new(
        secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    provided = signature_header.replace("sha256=", "").strip()
    return hmac.compare_digest(expected, provided)


ALERT_TEXT = {
    "NO_RESPONSE_ESCALATION": ("{name} ने चेक-इन कॉल का जवाब नहीं दिया।", "{name} did not answer the check-in."),
    "OTHER": ("{name} ने बताया कि उनकी तबीयत ठीक नहीं है।", "{name} said they are not feeling well."),
}


def build_alert_twiml(elderly_name: str, trigger_type: str, gather_url: str) -> str:
    hi, en = ALERT_TEXT.get(trigger_type, ALERT_TEXT["OTHER"])
    name = escape(elderly_name)
    return (
        "<Response>"
        f'<Gather numDigits="1" timeout="8" method="POST" action="{escape(gather_url)}">'
        f'<Say language="hi-IN" voice="Polly.Aditi">यह साथी है। {hi.format(name=name)} अगर आप मदद के लिए जा रहे हैं तो 1 दबाएं।</Say>'
        f'<Say language="en-IN" voice="Polly.Raveena">This is Saathi. {en.format(name=name)} Press 1 if you are responding.</Say>'
        "</Gather>"
        '<Say language="en-IN" voice="Polly.Raveena">No key pressed. Saathi will contact the next family member. Goodbye.</Say>'
        "</Response>"
    )


def call_proof(auth_token: Optional[str], incident_id: str, contact_id: str) -> str:
    return hmac.new((auth_token or "").encode(), f"{incident_id}/{contact_id}".encode(), hashlib.sha256).hexdigest()[:32]


def valid_twilio_signature(auth_token: Optional[str], url: str, params: Dict[str, str], signature: Optional[str]) -> bool:
    if not auth_token or not signature:
        return False
    parts = urlsplit(url)
    host = parts.hostname or ""
    default_port = 443 if parts.scheme == "https" else 80
    variants = {url, urlunsplit(parts._replace(netloc=f"{host}:{parts.port or default_port}")), urlunsplit(parts._replace(netloc=host))}
    body = "".join(f"{k}{v}" for k, v in sorted(params.items()))
    return any(
        hmac.compare_digest(base64.b64encode(hmac.new(auth_token.encode(), (u + body).encode(), hashlib.sha1).digest()).decode(), signature)
        for u in variants
    )


class TwilioVoiceProvider(VoiceProvider):
    name = "twilio"

    def __init__(self, account_sid: Optional[str], auth_token: Optional[str], from_number: Optional[str], public_base_url: Optional[str]):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number
        self.public_base_url = (public_base_url or "").rstrip("/")

    @property
    def is_configured(self) -> bool:
        return all([self.account_sid, self.auth_token, self.from_number, self.public_base_url])

    def initiate_call(
        self,
        *,
        session_id: str,
        phone_number: str,
        language: str,
        elderly_name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> VoiceCallInitiationResult:
        meta = metadata or {}
        contact_id = meta.get("contact_id", "none")
        ids = f"{session_id}/{contact_id}/{call_proof(self.auth_token, session_id, contact_id)}"
        resp = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Calls.json",
            auth=(self.account_sid, self.auth_token),
            data={
                "To": phone_number,
                "From": self.from_number,
                "Url": f"{self.public_base_url}/api/v1/voice/twilio/twiml/{ids}",
                "StatusCallback": f"{self.public_base_url}/api/v1/voice/twilio/status/{ids}",
            },
            timeout=10,
        )
        if resp.is_error:
            body = resp.json()
            raise RuntimeError(f"Twilio {resp.status_code} code {body.get('code')}: {body.get('message')}")
        return VoiceCallInitiationResult(
            provider_name=self.name,
            provider_call_id=resp.json()["sid"],
            raw_status=VoiceCallStatus.INITIATED,
            initiated_at_utc=datetime.now(timezone.utc),
        )

    def parse_callback(self, payload: Dict[str, Any]) -> VoiceCallCallbackPayload:
        status = {"completed": VoiceCallStatus.COMPLETED, "busy": VoiceCallStatus.BUSY, "failed": VoiceCallStatus.FAILED}
        return VoiceCallCallbackPayload(
            session_id=payload.get("incident_id", ""),
            provider_call_id=payload.get("CallSid", ""),
            call_status=status.get(payload.get("CallStatus", ""), VoiceCallStatus.NO_ANSWER),
        )


def get_voice_provider(provider_name: str, **kwargs: Any) -> VoiceProvider:
    """Factory returning the configured VoiceProvider, with MockVoiceProvider fallback."""
    normalized = (provider_name or "mock").strip().lower()
    if normalized == "exotel":
        exotel = ExotelVoiceProvider(**kwargs)
        if exotel.is_configured:
            return exotel
        logger.warning(
            "Exotel credentials missing; falling back to MockVoiceProvider"
        )
    return MockVoiceProvider()
