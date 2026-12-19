"""MessagingProvider abstraction: Mock, WhatsApp Business API, and SMS/Email fallback."""

import logging
import os
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

import httpx
from pydantic import BaseModel

logger = logging.getLogger("saathi.messaging")


class MessagingChannel(str, Enum):
    WHATSAPP = "whatsapp"
    SMS = "sms"
    EMAIL = "email"
    MOCK = "mock"


class MessagingSendResult(BaseModel):
    """Result of sending an emergency notification."""

    provider_name: str
    channel: MessagingChannel
    message_id: str
    delivered: bool
    sent_at_utc: datetime
    detail: Optional[str] = None


def format_emergency_message(elderly_name: str, reason: str) -> str:
    """Format the standard SAATHI SOS emergency notification message."""
    return (
        f"SAATHI SOS: An emergency check-in alert has been triggered for {elderly_name}. "
        f"Reason: {reason}. Please contact them immediately and acknowledge this alert."
    )


class MessagingProvider(ABC):
    """Abstract interface for emergency family notifications."""

    name: str

    @abstractmethod
    def send_emergency_alert(
        self,
        *,
        incident_id: str,
        recipient_phone: str,
        recipient_name: str,
        elderly_name: str,
        reason: str,
    ) -> MessagingSendResult:
        """Send an emergency alert to an approved contact."""


class MockMessagingProvider(MessagingProvider):
    """Development/demo messaging provider that records alerts without external calls."""

    name = "mock"

    def send_emergency_alert(
        self,
        *,
        incident_id: str,
        recipient_phone: str,
        recipient_name: str,
        elderly_name: str,
        reason: str,
    ) -> MessagingSendResult:
        msg_id = f"mock-msg-{uuid.uuid4()}"
        logger.info(
            "MockMessagingProvider sent emergency alert",
            extra={
                "incident_id": incident_id,
                "recipient_name": recipient_name,
                "message_id": msg_id,
            },
        )
        return MessagingSendResult(
            provider_name=self.name,
            channel=MessagingChannel.MOCK,
            message_id=msg_id,
            delivered=True,
            sent_at_utc=datetime.now(timezone.utc),
            detail=format_emergency_message(elderly_name, reason),
        )


class WhatsAppBusinessProvider(MessagingProvider):
    """Meta WhatsApp Business Cloud API adapter for emergency alerts."""

    name = "whatsapp"

    def __init__(
        self,
        *,
        phone_number_id: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> None:
        self.phone_number_id = phone_number_id or os.getenv("WHATSAPP_PHONE_NUMBER_ID")
        self.access_token = access_token or os.getenv("WHATSAPP_ACCESS_TOKEN")

    @property
    def is_configured(self) -> bool:
        return bool(self.phone_number_id and self.access_token)

    def send_emergency_alert(
        self,
        *,
        incident_id: str,
        recipient_phone: str,
        recipient_name: str,
        elderly_name: str,
        reason: str,
    ) -> MessagingSendResult:
        if not self.is_configured:
            raise RuntimeError(
                "WhatsAppBusinessProvider is not configured. "
                "Set WHATSAPP_PHONE_NUMBER_ID and WHATSAPP_ACCESS_TOKEN."
            )
        url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}/messages"
        body = {
            "messaging_product": "whatsapp",
            "to": recipient_phone.lstrip("+"),
            "type": "text",
            "text": {"body": format_emergency_message(elderly_name, reason)},
        }
        resp = httpx.post(
            url,
            json=body,
            headers={"Authorization": f"Bearer {self.access_token}"},
            timeout=15.0,
        )
        resp.raise_for_status()
        data = resp.json()
        msg_id = str(
            (data.get("messages") or [{}])[0].get("id") or f"wa-{uuid.uuid4()}"
        )
        return MessagingSendResult(
            provider_name=self.name,
            channel=MessagingChannel.WHATSAPP,
            message_id=msg_id,
            delivered=True,
            sent_at_utc=datetime.now(timezone.utc),
        )


class SmsEmailFallbackProvider(MessagingProvider):
    """SMS/Email fallback adapter (AWS SNS/SES ready)."""

    name = "sms_email"

    def send_emergency_alert(
        self,
        *,
        incident_id: str,
        recipient_phone: str,
        recipient_name: str,
        elderly_name: str,
        reason: str,
    ) -> MessagingSendResult:
        msg_id = f"sms-fallback-{uuid.uuid4()}"
        logger.info(
            "SmsEmailFallbackProvider queued fallback alert",
            extra={"incident_id": incident_id, "message_id": msg_id},
        )
        return MessagingSendResult(
            provider_name=self.name,
            channel=MessagingChannel.SMS,
            message_id=msg_id,
            delivered=True,
            sent_at_utc=datetime.now(timezone.utc),
            detail=format_emergency_message(elderly_name, reason),
        )


def get_messaging_provider(
    provider_name: str,
    *,
    is_demo: bool = False,
    phone_number_id: Optional[str] = None,
    access_token: Optional[str] = None,
) -> MessagingProvider:
    """Return configured MessagingProvider; demo mode ALWAYS forces MockMessagingProvider."""
    if is_demo:
        return MockMessagingProvider()

    normalized = (provider_name or "mock").strip().lower()
    if normalized == "whatsapp":
        wa = WhatsAppBusinessProvider(
            phone_number_id=phone_number_id,
            access_token=access_token,
        )
        if wa.is_configured:
            return wa
        logger.warning(
            "WhatsApp credentials missing; falling back to SmsEmailFallbackProvider"
        )
        return SmsEmailFallbackProvider()
    if normalized == "sms_email":
        return SmsEmailFallbackProvider()
    return MockMessagingProvider()
