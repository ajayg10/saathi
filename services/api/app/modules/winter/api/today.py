from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.modules.winter.schemas.today import WinterToday
from app.modules.winter.services.today import get_today

router = APIRouter(prefix="/winter", tags=["Winter Today"])


@router.get("/today", response_model=WinterToday)
def winter_today(
    lat: float = Query(default=28.61, ge=-90, le=90),
    lon: float = Query(default=77.21, ge=-180, le=180),
    scenario: Optional[Literal["cold_night", "dense_fog", "severe_air"]] = None,
    settings: Settings = Depends(get_settings),
) -> dict:
    payload = get_today(lat, lon, settings, scenario if settings.demo_enabled else None)
    return {**payload, "demo_mode": settings.demo_enabled}
