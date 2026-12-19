from fastapi import APIRouter

from app.modules.saathi.api import checkin_sessions, checkins, contacts, dashboard, incidents, profiles, speech, twilio_voice, voice_ai

router = APIRouter()
for module in (profiles, contacts, checkins, checkin_sessions, voice_ai, speech, twilio_voice, incidents, dashboard):
    router.include_router(module.router)
