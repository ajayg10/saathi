"""Pydantic models for health and versioned status endpoints."""

from datetime import datetime
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response schema for GET /health."""

    status: str = Field(json_schema_extra={"example": "ok"})
    service: str = Field(json_schema_extra={"example": "saathi-api"})
    version: str = Field(json_schema_extra={"example": "0.1.0"})
    environment: str = Field(json_schema_extra={"example": "development"})
    timestamp: datetime


class PhaseCapabilities(BaseModel):
    """Feature flags reflecting Phase 0 scope boundaries."""

    auth_configured: bool = False
    ai_enabled: bool = False
    telephony_enabled: bool = False
    emergency_workflows_enabled: bool = False


class StatusResponse(BaseModel):
    """Response schema for GET /api/v1/status."""

    status: str = Field(json_schema_extra={"example": "operational"})
    api_version: str = Field(json_schema_extra={"example": "v1"})
    service: str = Field(json_schema_extra={"example": "saathi-api"})
    region: str = Field(json_schema_extra={"example": "ap-south-1"})
    phase: str = Field(json_schema_extra={"example": "Phase 0 - Foundation"})
    capabilities: PhaseCapabilities
    timestamp: datetime
