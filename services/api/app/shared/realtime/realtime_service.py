"""Real-time WebSocket connection manager and event publisher (local + API Gateway)."""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from fastapi import WebSocket

from app.core.config import Settings
from app.core.security import AuthenticatedUser, UserRole
from app.db.dynamodb import get_table, query_paginated

logger = logging.getLogger("saathi.realtime")


class LocalWebSocketHub:
    """Tracks authenticated local FastAPI WebSocket clients by owner_id and role."""

    def __init__(self) -> None:
        self._connections: Set[Tuple[WebSocket, str, UserRole]] = set()
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self, websocket: WebSocket, user: AuthenticatedUser) -> None:
        self.loop = asyncio.get_running_loop()
        await websocket.accept()
        self._connections.add((websocket, user.sub, user.role))
        logger.info(
            "WebSocket client connected",
            extra={"owner_id": user.sub},
        )

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections = {
            entry for entry in self._connections if entry[0] is not websocket
        }

    async def broadcast_to_owner(
        self, owner_id: str, payload: Dict[str, Any]
    ) -> int:
        if not self._connections:
            return 0
        message = json.dumps(payload, default=str)
        stale: List[Tuple[WebSocket, str, UserRole]] = []
        sent = 0

        for entry in list(self._connections):
            ws, sub, role = entry
            if sub != owner_id and role != UserRole.ADMIN:
                continue
            try:
                await ws.send_text(message)
                sent += 1
            except Exception:
                stale.append(entry)

        for entry in stale:
            self._connections.discard(entry)
        return sent


ws_hub = LocalWebSocketHub()


def publish_realtime_event(
    settings: Settings,
    *,
    owner_id: str,
    event_type: str,
    entity_id: Optional[str] = None,
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    """Publish a real-time dashboard update to authorized local and AWS WebSocket clients."""
    payload: Dict[str, Any] = {
        "event_type": event_type,
        "owner_id": owner_id,
        "entity_id": entity_id,
        "detail": detail or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # 1. Local in-process WebSocket broadcast (works from both async and sync worker threads)
    if ws_hub.loop and ws_hub.loop.is_running():
        try:
            running_loop = asyncio.get_running_loop()
            if running_loop is ws_hub.loop:
                ws_hub.loop.create_task(ws_hub.broadcast_to_owner(owner_id, payload))
            else:
                asyncio.run_coroutine_threadsafe(
                    ws_hub.broadcast_to_owner(owner_id, payload), ws_hub.loop
                )
        except RuntimeError:
            asyncio.run_coroutine_threadsafe(
                ws_hub.broadcast_to_owner(owner_id, payload), ws_hub.loop
            )

    # 2. AWS API Gateway WebSocket broadcast (when WEBSOCKET_API_ENDPOINT is configured)
    if not settings.websocket_api_endpoint:
        return

    try:
        table = get_table(settings)
        conns = []
        for pk in (f"WS_OWNER#{owner_id}", "WS_ADMIN"):
            found, _ = query_paginated(
                table,
                limit=50,
                IndexName="GSI1",
                KeyConditionExpression=Key("GSI1PK").eq(pk) & Key("GSI1SK").begins_with("CONN#"),
            )
            conns += found
        if not conns:
            return

        mgmt = boto3.client(
            "apigatewaymanagementapi",
            endpoint_url=settings.websocket_api_endpoint,
            region_name=settings.aws_region,
        )
        encoded = json.dumps(payload, default=str).encode("utf-8")
        for conn in conns:
            conn_id = conn["connection_id"]
            try:
                mgmt.post_to_connection(ConnectionId=conn_id, Data=encoded)
            except ClientError as exc:
                if exc.response["Error"]["Code"] == "GoneException":
                    table.delete_item(
                        Key={"PK": f"WS_CONN#{conn_id}", "SK": "METADATA"}
                    )
                else:
                    logger.warning(
                        "Failed WebSocket post_to_connection %s: %s", conn_id, exc
                    )
    except Exception as exc:
        logger.warning("Failed AWS WebSocket broadcast: %s", exc)
