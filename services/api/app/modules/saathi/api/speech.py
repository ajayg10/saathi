import time
import uuid
from typing import Literal

import boto3
import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles

router = APIRouter(prefix="/voice", tags=["Browser voice"])
_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)

LANGUAGE_CODES = {"hi": "hi-IN", "en": "en-IN"}
DETECTED = {"hi-IN": "hi", "en-IN": "en"}
MEDIA_FORMATS = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/wav": "wav", "audio/mpeg": "mp3"}
MAX_AUDIO_BYTES = 2 * 1024 * 1024
TRANSCRIBE_WAIT_SECONDS = 25


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: Literal["hi", "en"] = "hi"


def _require_enabled(settings: Settings) -> None:
    if not settings.browser_voice_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Cloud voice is off; use browser speech and typed replies.")


@router.post("/tts")
def text_to_speech(
    payload: SpeechRequest, _: AuthenticatedUser = Depends(_family_or_admin), settings: Settings = Depends(get_settings)
) -> Response:
    _require_enabled(settings)
    audio = boto3.client("polly", region_name=settings.aws_region).synthesize_speech(
        Text=payload.text, OutputFormat="mp3", VoiceId="Kajal", Engine="neural", LanguageCode=LANGUAGE_CODES[payload.language]
    )["AudioStream"].read()
    return Response(content=audio, media_type="audio/mpeg")


@router.post("/transcribe")
def transcribe(
    audio: UploadFile = File(...),
    language: Literal["hi", "en"] = Form(default="hi"),
    _: AuthenticatedUser = Depends(_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_enabled(settings)
    media_format = MEDIA_FORMATS.get((audio.content_type or "").split(";")[0])
    if not media_format:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Unsupported audio format.")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Recording must be 30 seconds or shorter.")

    s3 = boto3.client("s3", region_name=settings.aws_region)
    service = boto3.client("transcribe", region_name=settings.aws_region)
    job = f"saathi-{uuid.uuid4()}"
    key = f"voice-tmp/{job}.{media_format}"
    s3.put_object(Bucket=settings.voice_temp_bucket, Key=key, Body=data)
    try:
        service.start_transcription_job(
            TranscriptionJobName=job,
            IdentifyLanguage=True,
            LanguageOptions=list(LANGUAGE_CODES.values()),
            MediaFormat=media_format,
            Media={"MediaFileUri": f"s3://{settings.voice_temp_bucket}/{key}"},
        )
        deadline = time.time() + TRANSCRIBE_WAIT_SECONDS
        while time.time() < deadline:
            result = service.get_transcription_job(TranscriptionJobName=job)["TranscriptionJob"]
            if result["TranscriptionJobStatus"] == "COMPLETED":
                transcript = httpx.get(result["Transcript"]["TranscriptFileUri"], timeout=5).json()
                return {
                    "text": transcript["results"]["transcripts"][0]["transcript"],
                    "language": DETECTED.get(result.get("LanguageCode") or "", language),
                }
            if result["TranscriptionJobStatus"] == "FAILED":
                raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not transcribe; please type the reply.")
            time.sleep(1)
        raise HTTPException(status.HTTP_504_GATEWAY_TIMEOUT, "Transcription took too long; please type the reply.")
    finally:
        s3.delete_object(Bucket=settings.voice_temp_bucket, Key=key)
        try:
            service.delete_transcription_job(TranscriptionJobName=job)
        except Exception:
            pass
