from typing import Literal, Optional

from pydantic import BaseModel, Field


class CrewResponse(BaseModel):
    action: Literal["ACCEPT", "PICKED_UP", "NOT_FOUND", "DECLINED", "SHELTERED"]


class CaseAction(BaseModel):
    action: Literal["reassign", "override_shelter", "close"]
    shelter_id: Optional[str] = None
    note: Optional[str] = Field(default=None, max_length=300)


class ShelterPatch(BaseModel):
    capacity: Optional[int] = Field(default=None, ge=0, le=1000)
    occupied: Optional[int] = Field(default=None, ge=0, le=1000)
