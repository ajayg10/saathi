import httpx

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
TIMEOUT_SECONDS = 4.0


def _get(url: str, params: dict) -> dict:
    response = httpx.get(url, params=params, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def fetch_weather(lat: float, lon: float) -> dict:
    data = _get(
        FORECAST_URL,
        {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,apparent_temperature,wind_speed_10m,visibility,relative_humidity_2m",
            "hourly": "temperature_2m",
            "daily": "temperature_2m_min,temperature_2m_max",
            "timezone": "auto",
            "forecast_days": 2,
        },
    )
    current = data["current"]
    now_hour = current["time"][:13]
    next_18h = [
        temp
        for ts, temp in zip(data["hourly"]["time"], data["hourly"]["temperature_2m"])
        if ts[:13] >= now_hour and temp is not None
    ][:18]
    return {
        "local_time": current["time"],
        "temperature": current.get("temperature_2m"),
        "apparent_temperature": current.get("apparent_temperature"),
        "wind_speed_kmh": current.get("wind_speed_10m"),
        "visibility_m": current.get("visibility"),
        "humidity": current.get("relative_humidity_2m"),
        "tonight_low": min(next_18h) if next_18h else None,
        "today_min": data["daily"]["temperature_2m_min"][0],
        "today_max": data["daily"]["temperature_2m_max"][0],
    }


def fetch_air(lat: float, lon: float) -> dict:
    current = _get(AIR_URL, {"latitude": lat, "longitude": lon, "current": "us_aqi,pm2_5", "timezone": "auto"})["current"]
    return {"us_aqi": current.get("us_aqi"), "pm2_5": current.get("pm2_5")}
