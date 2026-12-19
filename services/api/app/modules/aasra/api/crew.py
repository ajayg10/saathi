from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.db.dynamodb import get_table
from app.modules.aasra.schemas.requests import CrewResponse
from app.modules.aasra.services import dispatch, privacy
from app.modules.aasra.services.cases import get_case, get_shelter, plain

router = APIRouter(prefix="/aasra/crew", tags=["Aasra crew"])


def _maps(lat, lon) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"


@router.get("/{crew_token}/job")
def crew_job(crew_token: str, settings: Settings = Depends(get_settings)) -> dict:
    table = get_table(settings)
    van = dispatch.van_by_token(table, crew_token)
    result = {"van": {"van_id": van["van_id"], "name": van["name"], "status": van["status"], "simulated": van.get("simulated", True)}, "job": None}
    if not van.get("current_case_id"):
        return result
    case = get_case(table, van["current_case_id"])
    shelter = get_shelter(table, case["shelter_id"]) if case.get("shelter_id") else None
    result["job"] = {
        "case_id": case["case_id"],
        "status": case["status"],
        "priority": case["priority"],
        "reasons": case.get("reasons", []),
        "cues": case.get("cues", []),
        "summary_en": case.get("summary_en"),
        "summary_hi": case.get("summary_hi"),
        "note": case.get("note"),
        "lat": case["lat"],
        "lon": case["lon"],
        "maps_url": _maps(case["lat"], case["lon"]),
        "image_url": privacy.url(settings, table, case),
        "deadline_at": case.get("deadline_at"),
        "attempt": case["attempt"],
        "shelter": shelter and {"name": shelter["name"], "maps_url": _maps(shelter["lat"], shelter["lon"])},
        "simulated": case.get("simulated", False),
    }
    return plain(result)


@router.post("/{crew_token}/respond")
def crew_respond(crew_token: str, payload: CrewResponse, settings: Settings = Depends(get_settings)) -> dict:
    case = dispatch.crew_respond(get_table(settings), settings, crew_token, payload.action)
    return {"case_id": case["case_id"], "status": case["status"]}
