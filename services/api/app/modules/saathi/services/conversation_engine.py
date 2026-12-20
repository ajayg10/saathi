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
    "नमस्ते! मैं साथी हूँ। आप कैसे हैं? क्या आज आप ठीक महसूस कर रहे हैं? "
    "अगर आपको तुरंत मदद चाहिए, तो 9 दबाएँ या SOS बोलें।"
)
GREETING_EN = (
    "Hello! I am Saathi. How are you feeling today? Are you doing well? "
    "If you need urgent help at any time, press 9 or say 'SOS'."
)

HEATING_HI = (
    " आज रात बहुत ठंड होगी। क्या आपका हीटर या अंगीठी ठीक चल रही है?"
    " बंद कमरे में अंगीठी या हीटर जलाकर कभी न सोएँ। एक खिड़की थोड़ी खुली रखें।"
)
HEATING_EN = (
    " Tonight will be very cold. Is your heater working?"
    " Never sleep with an angithi or heater burning in a closed room; keep a window slightly open."
)

CONFIRM_SAFE_HI = (
    "बहुत अच्छा, यह सुनकर खुशी हुई कि आप ठीक हैं। क्या आपको आज किसी चीज़ या दवाई की ज़रूरत है?"
)
CONFIRM_SAFE_EN = (
    "I am glad to hear you are feeling well. Do you need any help with medicines or anything else today?"
)

CLOSING_SAFE_HI = (
    "धन्यवाद! अपना ख्याल रखें। साथी हमेशा आपके साथ है। नमस्ते।"
)
CLOSING_SAFE_EN = "Thank you! Please take care. Saathi is always here for you. Goodbye."

ASSISTANCE_HI = (
    "मैं समझ सकती हूँ। मैं अभी आपके परिवार को बता रही हूँ। "
    "वे जल्दी आपसे बात करेंगे। तब तक गरम कपड़े पहनें और आराम से बैठें।"
)
ASSISTANCE_EN = (
    "I understand. I am letting your family know right away so they can check in with you. "
    "Please stay warm and sit comfortably until they call."
)

SOS_HI = (
    "आपका SOS मिल गया है। मैं अभी आपके परिवार को बता रही हूँ। "
    "कृपया शांत रहें, मदद आ रही है।"
)
SOS_EN = (
    "Your SOS alert has been received. I am notifying your emergency contacts immediately. "
    "Please stay calm, help is on the way."
)

CLARIFY_HI = (
    "माफ़ कीजिए, मैं ठीक से समझ नहीं पाई। क्या आप ठीक हैं, या आपको मदद चाहिए?"
)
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

    if analysis.intent == CheckinOutcome.NEEDS_ASSISTANCE:
        reply = ASSISTANCE_HI if lang == PreferredLanguage.HI else ASSISTANCE_EN
        turns.append(ConversationTurn(speaker="assistant", text=reply, timestamp=datetime.now(timezone.utc)))
        return ConversationStepResponse(
            assistant_reply=reply,
            language=lang,
            sos_triggered=False,
            should_end_call=True,
            turns=turns,
            analysis=analysis,
            final_outcome=CheckinOutcome.NEEDS_ASSISTANCE,
            analysis_source=source,  # type: ignore[arg-type]
            raw_audio_stored=settings.store_raw_audio,
        )

    if analysis.intent == CheckinOutcome.SAFE:
        reply = CONFIRM_SAFE_HI if lang == PreferredLanguage.HI else CONFIRM_SAFE_EN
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
