from typing import List, Literal, Optional

from pydantic import BaseModel


class Weather(BaseModel):
    local_time: str
    temperature: Optional[float]
    apparent_temperature: Optional[float]
    wind_speed_kmh: Optional[float]
    visibility_m: Optional[float]
    humidity: Optional[float]
    tonight_low: Optional[float]
    today_min: Optional[float]
    today_max: Optional[float]


class Air(BaseModel):
    us_aqi: Optional[float]
    pm2_5: Optional[float]


class Text(BaseModel):
    en: str
    hi: str


class Reason(Text):
    code: str
    level: Literal["INFO", "CAUTION", "AVOID"]


class Cta(Text):
    service: Literal["saathi", "aasra"]
    href: str


class WinterToday(BaseModel):
    lat: float
    lon: float
    weather: Optional[Weather]
    air: Optional[Air]
    level: Literal["SAFE", "CAUTION", "AVOID"]
    reasons: List[Reason]
    tip: Optional[Text]
    cta: List[Cta]
    partial: bool
    source: str
    updated_at: str
    scenario: Optional[str] = None
    demo_mode: bool = False
