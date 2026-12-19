from typing import Optional

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.aasra.schemas.requests import CaseAction, ShelterPatch
from app.modules.aasra.services import demo, dispatch, privacy
from app.modules.aasra.services.cases import ACTIVE, CLOSED, cases_with_status, get_case, get_shelter, get_van, list_events, plain, query_gsi

router = APIRouter(prefix="/aasra", tags=["Aasra control room"])
admin = require_roles(UserRole.ADMIN)
HIDDEN = {"PK", "SK", "GSI1PK", "GSI1SK", "entity_type", "reporter_token", "execution_arn"}


def _view(item: dict) -> dict:
    return plain({k: v for k, v in item.items() if k not in HIDDEN})


@router.get("/cases")
def list_cases(
    state: str = "active", _: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)
) -> list:
    statuses = ACTIVE if state == "active" else CLOSED if state == "closed" else (state.upper(),)
    cases = cases_with_status(get_table(settings), statuses)
    return [_view(c) for c in sorted(cases, key=lambda c: (-int(c["priority"]), c["created_at"]))]


@router.get("/cases/{case_id}")
def case_detail(case_id: str, _: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)) -> dict:
    table = get_table(settings)
    case = get_case(table, case_id)
    shelter = get_shelter(table, case["shelter_id"]) if case.get("shelter_id") else None
    van = get_van(table, case["van_id"]) if case.get("van_id") else None
    return {
        **_view(case),
        "image_url": privacy.url(settings, table, case),
        "shelter": shelter and _view(shelter),
        "van": van and {"van_id": van["van_id"], "name": van["name"], "status": van["status"]},
        "events": list_events(table, case_id),
    }


@router.post("/cases/{case_id}/actions")
def case_action(
    case_id: str, payload: CaseAction, _: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)
) -> dict:
    case = dispatch.coordinator_action(get_table(settings), settings, case_id, payload.action, payload.shelter_id, payload.note)
    return _view(case)


@router.get("/shelters")
def list_shelters(_: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)) -> list:
    return [_view(s) for s in query_gsi(get_table(settings), "AASRA_SHELTER")]


@router.patch("/shelters/{shelter_id}")
def update_shelter(
    shelter_id: str, payload: ShelterPatch, _: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)
) -> dict:
    table = get_table(settings)
    shelter = get_shelter(table, shelter_id)
    if not shelter:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shelter not found.")
    capacity = payload.capacity if payload.capacity is not None else int(shelter["capacity"])
    occupied = payload.occupied if payload.occupied is not None else int(shelter["occupied"])
    available = capacity - occupied - int(shelter["held"])
    if available < 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Capacity must cover occupied plus held beds.")
    try:
        updated = table.update_item(
            Key={"PK": f"SHELTER#{shelter_id}", "SK": "META"},
            UpdateExpression="SET capacity = :c, occupied = :o, available = :a",
            ConditionExpression="held = :h",
            ExpressionAttributeValues={":c": capacity, ":o": occupied, ":a": available, ":h": shelter["held"]},
            ReturnValues="ALL_NEW",
        )["Attributes"]
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(status.HTTP_409_CONFLICT, "Beds changed meanwhile; refresh and try again.")
        raise
    return _view(updated)


@router.get("/vans")
def list_vans(_: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)) -> dict:
    return {"vans": [_view(v) for v in query_gsi(get_table(settings), "AASRA_VAN")], "demo_mode": settings.demo_enabled}


def _demo_only(settings: Settings) -> None:
    if not settings.demo_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Demo endpoints are disabled.")


@router.post("/demo/seed")
def demo_seed(_: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)) -> dict:
    _demo_only(settings)
    return {"vans": demo.seed(get_table(settings))}


@router.post("/demo/reset")
def demo_reset(_: AuthenticatedUser = Depends(admin), settings: Settings = Depends(get_settings)) -> dict:
    _demo_only(settings)
    return {"vans": demo.reset(get_table(settings))}
