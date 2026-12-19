import logging
import re
from typing import Iterable, List, Literal, Optional

from pydantic import BaseModel, Field

from app.core.config import Settings
from app.modules.aasra.services.scoring import CUE_LABELS
from app.shared.bedrock.client import converse_json

logger = logging.getLogger("saathi.aasra.triage")

Cue = Literal["elderly", "child", "no_blanket", "lying_on_ground", "injured_visible", "woman_alone"]
NEEDS_TO_CUE = {"elderly": "elderly", "child": "child", "woman": "woman_alone", "injured": "injured_visible"}
KEYWORDS = {
    "elderly": ("old", "elderly", "aged", "बुज़ुर्ग", "बुजुर्ग", "बूढ़", "दादा", "दादी"),
    "child": ("child", "kid", "baby", "boy", "girl", "बच्च", "बालक"),
    "no_blanket": ("no blanket", "without blanket", "no warm", "कंबल नहीं", "बिना कंबल", "कम्बल नहीं"),
    "lying_on_ground": ("lying", "on the ground", "footpath", "pavement", "ज़मीन", "जमीन", "फुटपाथ", "लेटा", "लेटी"),
    "injured_visible": ("injur", "bleed", "hurt", "wound", "घायल", "चोट", "खून"),
    "woman_alone": ("woman", "lady", "महिला", "औरत"),
}
SYSTEM_PROMPT = (
    "You assist a winter rescue service in India. Look at the blurred photo and the reporter's note about a person "
    "sleeping outside in the cold. Output ONLY JSON: "
    '{"cues":[],"summary_en":"...","summary_hi":"...","confidence":0.0}. '
    "cues may only contain: elderly, child, no_blanket, lying_on_ground, injured_visible, woman_alone. "
    "Include a cue only if it is clearly visible or stated. Summaries: one short neutral sentence each in English and Hindi. "
    "Never guess identity, name, religion, caste, ethnicity or any medical diagnosis. Do not describe faces."
)


class TriageResult(BaseModel):
    cues: List[Cue]
    summary_en: str = Field(max_length=300)
    summary_hi: str = Field(max_length=300)
    confidence: float = Field(ge=0, le=1)


def _summary(cues: List[str], lang: int) -> str:
    if not cues:
        return ("Reported: no details given.", "सूचना: कोई विवरण नहीं दिया गया।")[lang]
    return ("Reported: ", "सूचना: ")[lang] + ", ".join(CUE_LABELS[c][lang] for c in cues) + "."


def _mentions(text: str, word: str) -> bool:
    return bool(re.search(rf"\b{re.escape(word)}", text)) if word.isascii() else word in text


def rules(note: str, needs: Iterable[str]) -> dict:
    text = (note or "").lower()
    cues = {NEEDS_TO_CUE[n] for n in needs if n in NEEDS_TO_CUE}
    cues |= {cue for cue, words in KEYWORDS.items() if any(_mentions(text, w) for w in words)}
    ordered = [c for c in CUE_LABELS if c in cues]
    return {"cues": ordered, "summary_en": _summary(ordered, 0), "summary_hi": _summary(ordered, 1), "confidence": 0.5, "triage_source": "rules"}


def triage(settings: Settings, note: str, needs: Iterable[str], image: Optional[bytes]) -> dict:
    needs = list(needs)
    fallback = rules(note, needs)
    if not settings.bedrock_enabled:
        return fallback
    try:
        content = [{"image": {"format": "jpeg", "source": {"bytes": image}}}] if image else []
        content.append({"text": f"Reporter note: {note or '(none)'}"})
        result = TriageResult(**converse_json(settings, SYSTEM_PROMPT, content, max_tokens=300, timeout=8))
        cues = set(result.cues) | {NEEDS_TO_CUE[n] for n in needs if n in NEEDS_TO_CUE}
        return {
            "cues": [c for c in CUE_LABELS if c in cues],
            "summary_en": result.summary_en,
            "summary_hi": result.summary_hi,
            "confidence": result.confidence,
            "triage_source": "ai",
        }
    except Exception as exc:
        logger.warning("Bedrock triage failed, using rules: %s", exc)
        return fallback
