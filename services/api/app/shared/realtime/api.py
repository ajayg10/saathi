"""Authenticated FastAPI WebSocket endpoint for real-time dashboard updates."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status

from app.core.config import Settings, get_settings
from app.core.security import decode_token
from app.shared.realtime.realtime_service import ws_hub

router = APIRouter(tags=["Real-Time"])


@router.websocket("/ws/dashboard")
async def dashboard_websocket(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    """Authenticate client JWT and stream authorized dashboard/incident updates."""
    raw_token = token
    if not raw_token:
        auth_header = websocket.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header.split(" ", 1)[1].strip()

    if not raw_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        user = decode_token(raw_token, settings)
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_hub.connect(websocket, user)
    await websocket.send_json({"event_type": "CONNECTED", "owner_id": user.sub})
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event_type": "PONG"})
    except WebSocketDisconnect:
        ws_hub.disconnect(websocket)
    except Exception:
        ws_hub.disconnect(websocket)
