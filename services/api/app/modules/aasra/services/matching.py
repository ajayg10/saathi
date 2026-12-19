import logging
import math
from typing import Iterable, List, Set, Tuple

import boto3

from app.core.config import Settings

logger = logging.getLogger("saathi.aasra.matching")

ROAD_FACTOR = 1.4


def allowed_shelter_types(cues: Iterable[str]) -> Set[str]:
    cues = set(cues)
    if "child" in cues:
        return {"FAMILY"}
    if "woman_alone" in cues:
        return {"WOMEN", "FAMILY"}
    return {"MEN"}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))


def road_km(settings: Settings, lat: float, lon: float, points: List[dict]) -> List[float]:
    if settings.aasra_route_calculator_name and points:
        try:
            resp = boto3.client("location", region_name=settings.aws_region).calculate_route_matrix(
                CalculatorName=settings.aasra_route_calculator_name,
                DeparturePositions=[[lon, lat]],
                DestinationPositions=[[float(p["lon"]), float(p["lat"])] for p in points],
                TravelMode="Car",
                DistanceUnit="Kilometers",
            )
            return [cell["Distance"] for cell in resp["RouteMatrix"][0]]
        except Exception as exc:
            logger.warning("Route matrix failed, using straight-line distance: %s", exc)
    return [haversine_km(lat, lon, float(p["lat"]), float(p["lon"])) * ROAD_FACTOR for p in points]


def _ranked(settings: Settings, lat: float, lon: float, items: List[dict]) -> List[Tuple[float, dict]]:
    return sorted(zip(road_km(settings, lat, lon, items), items), key=lambda pair: pair[0])


def rank_shelters(settings: Settings, shelters: List[dict], lat: float, lon: float, cues: Iterable[str]) -> List[Tuple[float, dict]]:
    types = allowed_shelter_types(cues)
    return _ranked(settings, lat, lon, [s for s in shelters if s["type"] in types and s["available"] > 0])


def rank_vans(settings: Settings, vans: List[dict], lat: float, lon: float, exclude: Iterable[str] = ()) -> List[Tuple[float, dict]]:
    excluded = set(exclude)
    return _ranked(settings, lat, lon, [v for v in vans if v["status"] == "FREE" and v["van_id"] not in excluded])
