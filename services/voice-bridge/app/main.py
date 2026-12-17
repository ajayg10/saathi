"""ECS Fargate bidirectional WebSocket voice bridge for Exotel Connect Voice AI."""

import json
import logging
import os
from typing import Any, Dict, List

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("saathi.voice_bridge")

API_BASE_URL = os.getenv("SAATHI_API_BASE_URL", "http://localhost:8000").rstrip("/")

app = FastAPI(
    title="SAATHI Voice Bridge",
    version="0.1.0",
    description="Bidirectional WebSocket voice bridge for Exotel Connect Voice AI",
)


@app.get("/health")
def health() -> Dict[str, str]:
    """ALB target group health check endpoint."""
    return {"status": "ok", "service": "saathi-voice-bridge"}


@app.websocket("/ws/exotel/{session_id}")
async def exotel_voice_stream(
    websocket: WebSocket,
    session_id: str,
    language: str = "hi",
) -> None:
    """Handle bidirectional WebSocket audio/control frames from Exotel without storing raw audio."""
    await websocket.accept()
    turns: List[Dict[str, Any]] = []
    call_sid = ""
    logger.info("Voice bridge WebSocket connected", extra={"session_id": session_id})

    try:
        while True:
            raw = await websocket.receive_text()
            event = json.loads(raw)
            event_type = str(event.get("event", "")).lower()

            if event_type == "start":
                start_meta = event.get("start") or {}
                call_sid = str(start_meta.get("call_sid") or "")
                greeting = (
                    "Namaste! Main Saathi hoon. Aap kaise hain? Kya aaj aap theek mehsoos kar rahe hain?"
                    if language == "hi"
                    else "Hello! I am Saathi. How are you feeling today? Are you doing well?"
                )
                turns.append({"speaker": "assistant", "text": greeting})
                await websocket.send_json(
                    {
                        "event": "assistant_prompt",
                        "session_id": session_id,
                        "language": language,
                        "text": greeting,
                    }
                )

            elif event_type == "media":
                # Raw audio frames are processed transiently; never persisted by default.
                continue

            elif event_type in ("dtmf", "transcript"):
                digit = event.get("dtmf", {}).get("digit") if event_type == "dtmf" else None
                utterance = event.get("text") or (f"DTMF {digit}" if digit else "")
                if not utterance:
                    continue

                async with httpx.AsyncClient(timeout=10.0) as client:
                    step_resp = await client.post(
                        f"{API_BASE_URL}/api/v1/voice/conversation/step",
                        json={
                            "language": language,
                            "turns": turns,
                            "latest_user_utterance": utterance,
                            "dtmf_digit": digit,
                        },
                    )
                    if step_resp.status_code == 200:
                        data = step_resp.json()
                        turns = data["turns"]
                        await websocket.send_json(
                            {
                                "event": "assistant_prompt",
                                "session_id": session_id,
                                "text": data["assistant_reply"],
                                "sos_triggered": data["sos_triggered"],
                                "should_end_call": data["should_end_call"],
                            }
                        )
                        if data.get("should_end_call") and data.get("final_outcome"):
                            await client.post(
                                f"{API_BASE_URL}/api/v1/checkins/callbacks/voice",
                                json={
                                    "session_id": session_id,
                                    "provider_call_id": call_sid or f"ws-{session_id}",
                                    "call_status": "COMPLETED",
                                    "outcome": data["final_outcome"],
                                    "transcript_summary": (data.get("analysis") or {}).get(
                                        "conversation_summary"
                                    ),
                                },
                            )
                            break

            elif event_type == "stop":
                logger.info("Exotel stream stopped", extra={"session_id": session_id})
                break

    except WebSocketDisconnect:
        logger.info("Voice bridge WebSocket disconnected", extra={"session_id": session_id})
