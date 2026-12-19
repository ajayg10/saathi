import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.config import Settings, get_settings
from app.db.dynamodb import get_table
from app.modules.winter.services import open_meteo_client, safety_rules

logger = logging.getLogger("saathi.winter")

CACHE_SECONDS = 900
IST = timezone(timedelta(hours=5, minutes=30))
_cache: dict[str, tuple[float, dict]] = {}

BASELINE_WEATHER = {
    "temperature": 14.0, "apparent_temperature": 13.0, "wind_speed_kmh": 5.0, "visibility_m": 4000.0,
    "humidity": 70.0, "tonight_low": 11.0, "today_min": 10.0, "today_max": 20.0,
}
BASELINE_AIR = {"us_aqi": 90.0, "pm2_5": 30.0}
SCENARIOS = {
    "cold_night": ({"temperature": 6.0, "tonight_low": 3.0, "apparent_temperature": 4.0}, {}, "22:30"),
    "dense_fog": ({"visibility_m": 120.0}, {}, None),
    "severe_air": ({}, {"us_aqi": 320.0}, None),
}


def _compose(lat: float, lon: float, weather: Optional[dict], air: Optional[dict], scenario: Optional[str] = None) -> dict:
    hour = int(weather["local_time"][11:13]) if weather else datetime.now(IST).hour
    return {
        "lat": lat,
        "lon": lon,
        "weather": weather,
        "air": air,
        **safety_rules.evaluate(weather or {}, air or {}, hour),
        "partial": weather is None or air is None,
        "source": "Open-Meteo forecast and air-quality APIs" + (" (demo scenario overrides, simulated)" if scenario else ""),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "scenario": scenario,
    }


def _live(lat: float, lon: float) -> dict:
    weather = air = None
    try:
        weather = open_meteo_client.fetch_weather(lat, lon)
    except Exception as exc:
        logger.warning("Open-Meteo forecast failed: %s", exc)
    try:
        air = open_meteo_client.fetch_air(lat, lon)
    except Exception as exc:
        logger.warning("Open-Meteo air quality failed: %s", exc)
    return _compose(lat, lon, weather, air)


def _apply_scenario(live: dict, scenario: str) -> dict:
    weather_over, air_over, clock = SCENARIOS[scenario]
    local_time = (live["weather"] or {}).get("local_time") or datetime.now(IST).strftime("%Y-%m-%dT%H:%M")
    weather = {**BASELINE_WEATHER, **(live["weather"] or {}), **weather_over}
    weather["local_time"] = f"{local_time[:11]}{clock}" if clock else local_time
    return _compose(live["lat"], live["lon"], weather, {**BASELINE_AIR, **(live["air"] or {}), **air_over}, scenario)


def get_today(lat: float, lon: float, settings: Optional[Settings] = None, scenario: Optional[str] = None) -> dict:
    settings = settings or get_settings()
    lat, lon = round(lat, 1), round(lon, 1)
    key = f"{lat:.1f},{lon:.1f}"
    hit = _cache.get(key)
    payload = hit[1] if hit and hit[0] > time.time() else None

    aws_mode = settings.app_env.lower() != "development"
    db_key = {"PK": f"WINTER#{key}", "SK": "TODAY"}
    if payload is None and aws_mode:
        try:
            item = get_table(settings).get_item(Key=db_key).get("Item")
            if item and int(item["ttl"]) > time.time():
                payload = json.loads(item["payload"])
                _cache[key] = (int(item["ttl"]), payload)
        except Exception as exc:
            logger.warning("Winter cache read failed: %s", exc)

    if payload is None:
        payload = _live(lat, lon)
        if not payload["partial"]:
            expires = int(time.time()) + CACHE_SECONDS
            _cache[key] = (expires, payload)
            if aws_mode:
                try:
                    get_table(settings).put_item(Item={**db_key, "payload": json.dumps(payload), "ttl": expires})
                except Exception as exc:
                    logger.warning("Winter cache write failed: %s", exc)

    return _apply_scenario(payload, scenario) if scenario else payload


def get_tonight_low(lat: float, lon: float) -> Optional[float]:
    try:
        return (get_today(lat, lon)["weather"] or {}).get("tonight_low")
    except Exception as exc:
        logger.warning("Tonight's low unavailable: %s", exc)
        return None
