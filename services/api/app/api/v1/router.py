"""Root router for API v1."""

from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.checkin_sessions import router as checkin_sessions_router
from app.api.v1.endpoints.checkins import router as checkins_router
from app.api.v1.endpoints.contacts import router as contacts_router
from app.api.v1.endpoints.dashboard import router as dashboard_router
from app.api.v1.endpoints.incidents import router as incidents_router
from app.api.v1.endpoints.profiles import router as profiles_router
from app.api.v1.endpoints.realtime import router as realtime_router
from app.api.v1.endpoints.status import router as status_router
from app.api.v1.endpoints.voice_ai import router as voice_ai_router

api_v1_router = APIRouter()
api_v1_router.include_router(status_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(profiles_router)
api_v1_router.include_router(contacts_router)
api_v1_router.include_router(checkins_router)
api_v1_router.include_router(checkin_sessions_router)
api_v1_router.include_router(voice_ai_router)
api_v1_router.include_router(incidents_router)
api_v1_router.include_router(realtime_router)
api_v1_router.include_router(dashboard_router)
