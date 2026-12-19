"""Hindi/English conversational voice check-in engine."""

from datetime import datetime, timezone
from typing import List

from app.core.config import Settings
from app.shared.providers.voice import CheckinOutcome
from app.modules.saathi.schemas.profile import PreferredLanguage
from app.modules.saathi.schemas.voice_ai import (
    ConversationStepRequest,
    ConversationStepResponse,
    ConversationTurn,
)
from app.modules.saathi.services.bedrock_analyzer import analyze_conversation, detect_explicit_sos

GREETING_HI = (
    "Namaste! Main Saathi hoon. Aap kaise hain? Kya aaj aap theek mehsoos kar rahe hain? "
    "Agar aapko turant madad chahiye, toh 9 dabayein ya 'SOS' bolein."
)
GREETING_EN = (
    "Hello! I am Saathi. How are you feeling today? Are you doing well? "
    "If you need urgent help at any time, press 9 or say 'SOS'."
)

HEATING_HI = (
    " Aaj raat bahut thand hogi. Kya aapka heater ya angithi theek chal raha hai?"
    " Band kamre mein angithi ya heater jalakar kabhi na soyein, ek khidki thodi khuli rakhein."
)
HEATING_EN = (
    " Tonight will be very cold. Is your heater working?"
    " Never sleep with an angithi or heater burning in a closed room; keep a window slightly open."
)

CONFIRM_SAFE_HI = (
    "Bahut accha, yeh sunkar khushi hui ki aap theek hain. Kya aapko aaj kisi cheez ya dawai ki zaroorat hai?"
)
CONFIRM_SAFE_EN = (
    "I am glad to hear you are feeling well. Do you need any help with medicines or anything else today?"
)

CLOSING_SAFE_HI = "Dhanyavaad! Apna khayal rakhein. Saathi hamesha aapke saath hai. Namaste."
CLOSING_SAFE_EN = "Thank you! Please take care. Saathi is always here for you. Goodbye."

ASSISTANCE_HI = (
    "Main samajh sakti hoon. Main aapke parivaar ke sadasya ko abhi batati hoon taaki woh aapse baat kar sakein. "
    "Kya aap surakshit jagah par baithe hain?"
)
ASSISTANCE_EN = (
    "I understand. I am letting your family caregiver know right away so they can check in with you. "
    "Are you seated comfortably and safe right now?"
)

SOS_HI = (
    "Aapka SOS alert mil gaya hai. Main turant aapke emergency contacts ko suchit kar rahi hoon. "
    "Kripya shant rahein, madad aa rahi hai."
)
SOS_EN = (
    "Your SOS alert has been received. I am notifying your emergency contacts immediately. "
    "Please stay calm, help is on the way."
)

CLARIFY_HI = "Maaf kijiye, main theek se samajh nahi paayi. Kya aap theek hain, ya aapko kisi madad ki zaroorat hai?"
CLARIFY_EN = "I am sorry, I did not catch that clearly. Are you feeling well today, or do you need assistance?"


def get_initial_greeting(language: PreferredLanguage) -> str:
    return GREETING_HI if language == PreferredLanguage.HI else GREETING_EN


def advance_conversation(
    settings: Settings,
    request: ConversationStepRequest,
    cold_night: bool = False,
) -> ConversationStepResponse:
    """Advance a multi-turn Hindi/English voice check-in and run safety-guarded AI analysis."""
    lang = request.language
    turns: List[ConversationTurn] = list(request.turns)

    if not turns:
        greeting = get_initial_greeting(lang)
        if cold_night:
            greeting += HEATING_HI if lang == PreferredLanguage.HI else HEATING_EN
        turns.append(
            ConversationTurn(
                speaker="assistant",
                text=greeting,
                timestamp=datetime.now(timezone.utc),
            )
        )
        if not request.latest_user_utterance and not request.dtmf_digit:
            return ConversationStepResponse(
                assistant_reply=greeting,
                language=lang,
                sos_triggered=False,
                should_end_call=False,
                turns=turns,
                raw_audio_stored=settings.store_raw_audio,
            )

    if request.latest_user_utterance or request.dtmf_digit:
        turns.append(
            ConversationTurn(
                speaker="elder",
                text=request.latest_user_utterance or f"DTMF {request.dtmf_digit}",
                dtmf=request.dtmf_digit,
                timestamp=datetime.now(timezone.utc),
            )
        )

    sos_triggered = detect_explicit_sos(turns)
    if sos_triggered:
        reply = SOS_HI if lang == PreferredLanguage.HI else SOS_EN
        turns.append(
            ConversationTurn(
                speaker="assistant",
                text=reply,
                timestamp=datetime.now(timezone.utc),
            )
        )
        analysis, source = analyze_conversation(settings, turns, lang)
        return ConversationStepResponse(
            assistant_reply=reply,
            language=lang,
            sos_triggered=True,
            should_end_call=True,
            turns=turns,
            analysis=analysis,
            final_outcome=CheckinOutcome.EMERGENCY,
            analysis_source=source,  # type: ignore[arg-type]
            raw_audio_stored=settings.store_raw_audio,
        )

    elder_count = sum(1 for t in turns if t.speaker == "elder")
    analysis, source = analyze_conversation(settings, turns, lang)

    # Multi-turn confirmation before closing unless finalize=True or >= 2 elder turns
    if request.finalize or elder_count >= 2:
        if analysis.intent == CheckinOutcome.SAFE:
            reply = CLOSING_SAFE_HI if lang == PreferredLanguage.HI else CLOSING_SAFE_EN
        elif analysis.intent == CheckinOutcome.NEEDS_ASSISTANCE:
            reply = ASSISTANCE_HI if lang == PreferredLanguage.HI else ASSISTANCE_EN
        elif analysis.intent == CheckinOutcome.EMERGENCY:
            reply = SOS_HI if lang == PreferredLanguage.HI else SOS_EN
        else:
            reply = CLARIFY_HI if lang == PreferredLanguage.HI else CLARIFY_EN

        turns.append(
            ConversationTurn(
                speaker="assistant",
                text=reply,
                timestamp=datetime.now(timezone.utc),
            )
        )
        return ConversationStepResponse(
            assistant_reply=reply,
            language=lang,
            sos_triggered=analysis.intent == CheckinOutcome.EMERGENCY,
            should_end_call=True,
            turns=turns,
            analysis=analysis,
            final_outcome=analysis.intent,
            analysis_source=source,  # type: ignore[arg-type]
            raw_audio_stored=settings.store_raw_audio,
        )

    # Turn 1 follow-up / confirmation question
    if analysis.intent == CheckinOutcome.SAFE:
        reply = CONFIRM_SAFE_HI if lang == PreferredLanguage.HI else CONFIRM_SAFE_EN
    elif analysis.intent == CheckinOutcome.NEEDS_ASSISTANCE:
        reply = ASSISTANCE_HI if lang == PreferredLanguage.HI else ASSISTANCE_EN
    else:
        reply = CLARIFY_HI if lang == PreferredLanguage.HI else CLARIFY_EN

    turns.append(
        ConversationTurn(
            speaker="assistant",
            text=reply,
            timestamp=datetime.now(timezone.utc),
        )
    )
    return ConversationStepResponse(
        assistant_reply=reply,
        language=lang,
        sos_triggered=False,
        should_end_call=False,
        turns=turns,
        analysis=analysis,
        analysis_source=source,  # type: ignore[arg-type]
        raw_audio_stored=settings.store_raw_audio,
    )
