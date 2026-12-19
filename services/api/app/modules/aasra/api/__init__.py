from fastapi import APIRouter

from app.modules.aasra.api import control_room, crew, public_reports

router = APIRouter()
for module in (public_reports, crew, control_room):
    router.include_router(module.router)
