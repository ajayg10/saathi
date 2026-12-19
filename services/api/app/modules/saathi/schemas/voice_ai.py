"""Pydantic schemas for conversational voice check-ins and Bedrock AI analysis."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.shared.providers.voice import CheckinOutcome
from app.modules.saathi.schemas.profile import PreferredLanguage


class ConversationTurn(BaseModel):
    """Single turn in a voice check-in conversation."""

    speaker: Literal["assistant", "elder"]
    text: str = Field(min_length=1, max_length=1000)
    dtmf: Optional[str] = Field(default=None, max_length=4)
    timestamp: Optional[datetime] = None


class CheckinAnalysisResult(BaseModel):
    """Strict structured JSON schema required from Amazon Bedrock Nova or fallback."""

    intent: CheckinOutcome
    confidence: float = Field(ge=0.0, le=1.0)
    distress_indicators: List[str] = Field(default_factory=list)
    user_requested_help: bool = False
    conversation_summary: str = Field(min_length=1, max_length=600)
    recommended_next_step: str = Field(min_length=1, max_length=300)


class ConversationStepRequest(BaseModel):
    """Request to advance or simulate a multi-turn Hindi/English voice check-in."""

    language: PreferredLanguage = PreferredLanguage.HI
    turns: List[ConversationTurn] = Field(default_factory=list)
    latest_user_utterance: Optional[str] = Field(default=None, max_length=500)
    dtmf_digit: Optional[str] = Field(default=None, max_length=4)
    finalize: bool = False
    scenario: Optional[Literal["cold_night"]] = None


class ConversationStepResponse(BaseModel):
    """Response from the conversational engine with next prompt and optional final analysis."""

    assistant_reply: str
    language: PreferredLanguage
    sos_triggered: bool = False
    should_end_call: bool = False
    turns: List[ConversationTurn]
    analysis: Optional[CheckinAnalysisResult] = None
    final_outcome: Optional[CheckinOutcome] = None
    analysis_source: Optional[Literal["bedrock_nova", "deterministic_fallback"]] = None
    raw_audio_stored: bool = False
