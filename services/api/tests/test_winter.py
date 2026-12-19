from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.winter.services import open_meteo_client
from app.modules.winter.services.safety_rules import evaluate

MILD = {"tonight_low": 14.0, "apparent_temperature": 18.0, "visibility_m": 10000.0}


@pytest.mark.parametrize(
    ("weather", "aqi", "hour", "level", "codes", "tip"),
    [
        (MILD, 90, 12, "SAFE", ["NO_MAJOR_RISKS"], False),
        (MILD, 120, 12, "SAFE", ["AQI_SENSITIVE"], False),
        (MILD, 170, 12, "CAUTION", ["AQI_UNHEALTHY"], False),
        (MILD, 250, 12, "AVOID", ["AQI_VERY_UNHEALTHY"], False),
        (MILD, 350, 22, "AVOID", ["AQI_HAZARDOUS"], True),
        ({**MILD, "tonight_low": 1.5}, 90, 12, "AVOID", ["SEVERE_COLD"], True),
        ({**MILD, "tonight_low": 3.0}, 350, 12, "AVOID", ["COLD_WAVE", "AQI_HAZARDOUS"], True),
        ({**MILD, "apparent_temperature": 4.0}, 90, 7, "CAUTION", ["WIND_CHILL"], True),
        ({**MILD, "visibility_m": 150.0}, 90, 12, "CAUTION", ["FOG_DENSE"], False),
        ({**MILD, "visibility_m": 40.0}, 90, 12, "AVOID", ["FOG_SEVERE"], False),
    ],
)
def test_safety_rules(weather, aqi, hour, level, codes, tip):
    result = evaluate(weather, {"us_aqi": aqi}, hour)
    assert result["level"] == level
    assert [r["code"] for r in result["reasons"]] == codes
    assert (result["tip"] is not None) == tip


def test_partial_result_when_air_quality_fails():
    forecast = {
        "current": {"time": "2026-12-19T21:00", "temperature_2m": 9.0, "apparent_temperature": 6.5,
                    "wind_speed_10m": 8.0, "visibility": 180.0, "relative_humidity_2m": 88},
        "hourly": {"time": ["2026-12-19T21:00", "2026-12-20T06:00"], "temperature_2m": [9.0, 3.5]},
        "daily": {"temperature_2m_min": [5.0], "temperature_2m_max": [19.0]},
    }

    def fake_get(url, params):
        if url == open_meteo_client.AIR_URL:
            raise httpx.ConnectTimeout("timeout")
        return forecast

    with patch.object(open_meteo_client, "_get", side_effect=fake_get):
        body = TestClient(app).get("/api/v1/winter/today?lat=26.85&lon=80.95").json()
    assert body["partial"] is True and body["air"] is None
    assert body["weather"]["tonight_low"] == 3.5
    assert body["level"] == "CAUTION"
