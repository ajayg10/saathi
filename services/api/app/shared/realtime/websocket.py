"""AWS API Gateway WebSocket Lambda handlers ($connect, $disconnect, $default)."""

import json
import logging
import time
from typing import Any, Dict

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import UserRole, decode_token
from app.db.dynamodb import get_table

logger = logging.getLogger("saathi.handlers.websocket")


def connect_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Authenticate JWT on $connect and persist connection in DynamoDB."""
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)

    connection_id = event["requestContext"]["connectionId"]
    query = event.get("queryStringParameters") or {}
    headers = event.get("headers") or {}
    token = query.get("token")
    if not token:
        auth = headers.get("Authorization") or headers.get("authorization") or ""
        if auth.lower().startswith("bearer "):
            token = auth.split(" ", 1)[1].strip()

    if not token:
        return {"statusCode": 401, "body": "Unauthorized"}

    try:
        user = decode_token(token, settings)
    except Exception:
        return {"statusCode": 401, "body": "Invalid token"}

    table = get_table(settings)
    ttl_epoch = int(time.time()) + 86400
    table.put_item(
        Item={
            "PK": f"WS_CONN#{connection_id}",
            "SK": "METADATA",
            "GSI1PK": "WS_ADMIN" if user.role == UserRole.ADMIN else f"WS_OWNER#{user.sub}",
            "GSI1SK": f"CONN#{connection_id}",
            "entity_type": "WS_CONNECTION",
            "connection_id": connection_id,
            "owner_id": user.sub,
            "role": user.role.value,
            "ttl": ttl_epoch,
        }
    )
    logger.info("WebSocket $connect authorized", extra={"owner_id": user.sub})
    return {"statusCode": 200, "body": "Connected"}


def disconnect_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Remove disconnected WebSocket client from DynamoDB."""
    settings = get_settings()
    connection_id = event["requestContext"]["connectionId"]
    table = get_table(settings)
    table.delete_item(Key={"PK": f"WS_CONN#{connection_id}", "SK": "METADATA"})
    return {"statusCode": 200, "body": "Disconnected"}


def default_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Handle keepalive/ping frames on $default."""
    return {"statusCode": 200, "body": json.dumps({"event_type": "PONG"})}
