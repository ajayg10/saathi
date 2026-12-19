from typing import Iterable, List, Optional, Tuple

CUE_LABELS = {
    "elderly": ("elderly person", "बुज़ुर्ग व्यक्ति"),
    "child": ("child", "बच्चा"),
    "no_blanket": ("no blanket", "कंबल नहीं"),
    "lying_on_ground": ("lying on the ground", "ज़मीन पर लेटा"),
    "injured_visible": ("visible injury", "चोट दिख रही है"),
    "woman_alone": ("woman alone", "अकेली महिला"),
}
WEIGHTS = {"elderly": 20, "child": 20, "no_blanket": 15, "lying_on_ground": 10, "injured_visible": 15}


def score(cues: Iterable[str], tonight_low: Optional[float], hour: int) -> Tuple[int, List[str]]:
    cues = set(cues)
    total, reasons = 30, ["Base priority +30"]
    for cue, weight in WEIGHTS.items():
        if cue in cues:
            total += weight
            reasons.append(f"{CUE_LABELS[cue][0].capitalize()} +{weight}")
    if tonight_low is not None:
        bonus = 20 if tonight_low <= 2 else 15 if tonight_low <= 4 else 8 if tonight_low <= 8 else 0
        if bonus:
            total += bonus
            reasons.append(f"Tonight's low {tonight_low:.0f}°C +{bonus}")
    if hour >= 23 or hour < 5:
        total += 5
        reasons.append("Late night (11 PM to 5 AM) +5")
    return min(total, 100), reasons
