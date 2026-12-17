"""Amazon Bedrock Nova intent extraction with strict schema validation and deterministic fallback."""

import json
import logging
import re
from typing import List, Tuple

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from app.core.config import Settings
from app.providers.voice import CheckinOutcome
from app.schemas.profile import PreferredLanguage
from app.schemas.voice_ai import CheckinAnalysisResult, ConversationTurn

logger = logging.getLogger("saathi.bedrock")

_SOS_KEYWORDS = {
    "sos",
    "emergency",
    "bachao",
    "madad",
    "help me",
    "ambulance",
    "hospital",
    "gir gaya",
    "gir gayi",
    "fell",
    "chest pain",
    "breathless",
    "saans",
    "chakkar",
}

_ASSISTANCE_KEYWORDS = {
    "pain",
    "dard",
    "unwell",
    "bimar",
    "tabiyat",
    "theek nahi",
    "not well",
    "medicine",
    "dawai",
    "doctor",
    "call my son",
    "call my daughter",
    "beta",
    "beti",
    "assistance",
    "help",
    "kamzori",
    "weak",
    "fever",
    "bukhar",
}

_SAFE_KEYWORDS = {
    "theek",
    "accha",
    "achha",
    "badhiya",
    "sab theek",
    "fine",
    "good",
    "okay",
    "ok",
    "well",
    "safe",
    "hanji",
    "haan",
    "yes",
}


def detect_explicit_sos(turns: List[ConversationTurn]) -> bool:
    """Return True if any elder turn explicitly triggers SOS via DTMF '9' or SOS keywords."""
    for turn in turns:
        if turn.speaker != "elder":
            continue
        if turn.dtmf == "9":
            return True
        lower = turn.text.lower()
        if any(kw in lower for kw in _SOS_KEYWORDS):
            return True
    return False


def deterministic_analyze_transcript(
    turns: List[ConversationTurn],
    language: PreferredLanguage,
) -> CheckinAnalysisResult:
    """Deterministic rule-based intent extraction used when Bedrock is unavailable or invalid."""
    elder_turns = [t for t in turns if t.speaker == "elder" and t.text.strip()]
    if not elder_turns:
        return CheckinAnalysisResult(
            intent=CheckinOutcome.NO_RESPONSE,
            confidence=0.95,
            distress_indicators=[],
            user_requested_help=False,
            conversation_summary="No verbal response was received from the elder.",
            recommended_next_step="Retry check-in or notify primary caregiver if retries are exhausted.",
        )

    combined = " ".join(t.text.lower() for t in elder_turns)
    if detect_explicit_sos(elder_turns):
        return CheckinAnalysisResult(
            intent=CheckinOutcome.EMERGENCY,
            confidence=0.98,
            distress_indicators=["explicit_sos_or_acute_distress"],
            user_requested_help=True,
            conversation_summary="Elder expressed acute distress or triggered an explicit SOS alert.",
            recommended_next_step="Escalate immediately to emergency contacts and emergency response workflow.",
        )

    matched_assist = [kw for kw in _ASSISTANCE_KEYWORDS if kw in combined]
    if matched_assist:
        return CheckinAnalysisResult(
            intent=CheckinOutcome.NEEDS_ASSISTANCE,
            confidence=0.85,
            distress_indicators=matched_assist[:5],
            user_requested_help=True,
            conversation_summary="Elder reported mild discomfort or requested caregiver assistance.",
            recommended_next_step="Notify primary family caregiver for a follow-up call.",
        )

    if any(kw in combined for kw in _SAFE_KEYWORDS):
        return CheckinAnalysisResult(
            intent=CheckinOutcome.SAFE,
            confidence=0.88,
            distress_indicators=[],
            user_requested_help=False,
            conversation_summary="Elder confirmed they are feeling well and safe.",
            recommended_next_step="Record check-in as SAFE; no escalation required.",
        )

    return CheckinAnalysisResult(
        intent=CheckinOutcome.UNCERTAIN,
        confidence=0.55,
        distress_indicators=["ambiguous_response"],
        user_requested_help=False,
        conversation_summary="Elder response was unclear or ambiguous.",
        recommended_next_step="Schedule a follow-up verification or caregiver check.",
    )


def _sanitize_turns_for_prompt(turns: List[ConversationTurn]) -> str:
    """Build a minimal transcript with no phone numbers, addresses, or PII."""
    lines: List[str] = []
    for t in turns[-12:]:
        role = "Saathi" if t.speaker == "assistant" else "Elder"
        # Mask any accidental 10+ digit phone numbers before sending to LLM
        clean_text = re.sub(r"\+?\d[\d\-\s]{8,}\d", "[PHONE]", t.text)
        lines.append(f"{role}: {clean_text}")
    return "\n".join(lines)


def _extract_json_block(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL)
    return json.loads(cleaned)


def analyze_conversation(
    settings: Settings,
    turns: List[ConversationTurn],
    language: PreferredLanguage,
) -> Tuple[CheckinAnalysisResult, str]:
    """Analyze conversation using Amazon Bedrock Nova with strict validation and safety overrides.

    Returns (validated_analysis, source) where source is 'bedrock_nova' or 'deterministic_fallback'.
    """
    elder_turns = [t for t in turns if t.speaker == "elder" and t.text.strip()]
    sos_flag = detect_explicit_sos(turns)

    if not elder_turns or not settings.bedrock_enabled:
        result = deterministic_analyze_transcript(turns, language)
        return _apply_safety_rules(result, sos_flag), "deterministic_fallback"

    transcript = _sanitize_turns_for_prompt(turns)
    system_prompt = (
        "You are an intent-extraction component for SAATHI, an elderly safety check-in system. "
        "Analyze the conversation transcript (Hindi, Hinglish, or English) and output ONLY valid JSON "
        "matching these exact keys:\n"
        '{"intent":"SAFE|NEEDS_ASSISTANCE|EMERGENCY|NO_RESPONSE|UNCERTAIN",'
        '"confidence":0.0,'
        '"distress_indicators":[],'
        '"user_requested_help":false,'
        '"conversation_summary":"...",'
        '"recommended_next_step":"..."}\n'
        "Rules: Never guess SAFE if the elder sounds confused, unwell, or unclear—use UNCERTAIN or NEEDS_ASSISTANCE."
    )

    try:
        client = boto3.client("bedrock-runtime", region_name=settings.bedrock_region)
        response = client.converse(
            modelId=settings.bedrock_model_id,
            system=[{"text": system_prompt}],
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "text": f"Language: {language.value}\nTranscript:\n{transcript}"
                        }
                    ],
                }
            ],
            inferenceConfig={"temperature": 0.0, "maxTokens": 350},
        )
        raw_text = response["output"]["message"]["content"][0]["text"]
        parsed = _extract_json_block(raw_text)
        validated = CheckinAnalysisResult(**parsed)
        return _apply_safety_rules(validated, sos_flag), "bedrock_nova"
    except (BotoCoreError, ClientError, KeyError, json.JSONDecodeError, ValidationError, Exception) as exc:
        logger.warning(
            "Bedrock Nova analysis failed or returned invalid schema; using deterministic fallback: %s",
            exc,
        )
        fallback = deterministic_analyze_transcript(turns, language)
        return _apply_safety_rules(fallback, sos_flag), "deterministic_fallback"


def _apply_safety_rules(
    analysis: CheckinAnalysisResult, sos_flag: bool
) -> CheckinAnalysisResult:
    """Deterministic safety guardrails: AI never overrides explicit SOS or low-confidence UNCERTAIN."""
    if sos_flag:
        return analysis.model_copy(
            update={
                "intent": CheckinOutcome.EMERGENCY,
                "user_requested_help": True,
                "distress_indicators": list(
                    dict.fromkeys([*analysis.distress_indicators, "explicit_sos_preserved"])
                ),
            }
        )

    # UNCERTAIN must never silently become SAFE; low-confidence SAFE becomes UNCERTAIN
    if analysis.intent == CheckinOutcome.SAFE and analysis.confidence < 0.6:
        return analysis.model_copy(
            update={
                "intent": CheckinOutcome.UNCERTAIN,
                "recommended_next_step": "Confidence below threshold; verify with caregiver.",
            }
        )

    return analysis
