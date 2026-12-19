LEVELS = ("SAFE", "CAUTION", "AVOID")

HEATER_TIP = {
    "en": "Never sleep with an angithi or coal/gas heater in a closed room; keep a window open (carbon monoxide).",
    "hi": "बंद कमरे में अंगीठी या कोयले/गैस के हीटर के साथ कभी न सोएं; एक खिड़की खुली रखें (कार्बन मोनोऑक्साइड का खतरा)।",
}

COLD_CTA = [
    {
        "service": "saathi",
        "href": "/saathi/dashboard",
        "en": "Check on an elder living alone (Saathi)",
        "hi": "अकेले रहने वाले बुज़ुर्ग का हालचाल लें (साथी)",
    },
    {
        "service": "aasra",
        "href": "/aasra/report",
        "en": "Seen someone sleeping out in the cold? Report it (Aasra)",
        "hi": "किसी को ठंड में बाहर सोते देखा? सूचना दें (आसरा)",
    },
]


def _reason(code: str, level: str, en: str, hi: str) -> dict:
    return {"code": code, "level": level, "en": en, "hi": hi}


def evaluate(weather: dict, air: dict, hour: int) -> dict:
    reasons = []
    low = weather.get("tonight_low")
    if low is not None and low <= 2:
        reasons.append(_reason(
            "SEVERE_COLD", "AVOID",
            f"Tonight's low is {low:.0f}°C: severe cold. Elders and people without shelter should not stay out late.",
            f"आज रात न्यूनतम तापमान {low:.0f}°C: भीषण ठंड। बुज़ुर्ग और बेघर लोग देर रात बाहर न रहें।",
        ))
    elif low is not None and low <= 4:
        reasons.append(_reason(
            "COLD_WAVE", "CAUTION",
            f"Tonight's low is {low:.0f}°C: cold-wave level. Dress in layers and limit late outings.",
            f"आज रात न्यूनतम तापमान {low:.0f}°C: शीतलहर जैसी ठंड। गर्म कपड़े पहनें, देर रात कम निकलें।",
        ))

    feels = weather.get("apparent_temperature")
    if feels is not None and feels <= 5:
        reasons.append(_reason(
            "WIND_CHILL", "CAUTION",
            f"It feels like {feels:.0f}°C outside (wind chill). Cover head, ears and hands.",
            f"बाहर {feels:.0f}°C जैसा महसूस हो रहा है (ठंडी हवा)। सिर, कान और हाथ ढकें।",
        ))

    visibility = weather.get("visibility_m")
    if visibility is not None and visibility < 50:
        reasons.append(_reason(
            "FOG_SEVERE", "AVOID",
            f"Very dense fog (visibility {visibility:.0f} m). Avoid driving.",
            f"बहुत घना कोहरा (दृश्यता {visibility:.0f} मीटर)। गाड़ी चलाने से बचें।",
        ))
    elif visibility is not None and visibility < 200:
        reasons.append(_reason(
            "FOG_DENSE", "CAUTION",
            f"Dense fog (visibility {visibility:.0f} m). Drive slowly with low-beam lights.",
            f"घना कोहरा (दृश्यता {visibility:.0f} मीटर)। धीमे चलें, लो-बीम लाइट रखें।",
        ))

    aqi = air.get("us_aqi")
    if aqi is not None and aqi > 300:
        reasons.append(_reason(
            "AQI_HAZARDOUS", "AVOID",
            f"Hazardous air (AQI {aqi:.0f}). Stay indoors; avoid all outdoor exertion.",
            f"खतरनाक हवा (AQI {aqi:.0f})। घर के अंदर रहें, बाहर कोई मेहनत न करें।",
        ))
    elif aqi is not None and aqi > 200:
        reasons.append(_reason(
            "AQI_VERY_UNHEALTHY", "AVOID",
            f"Very unhealthy air (AQI {aqi:.0f}). Avoid outdoor exercise.",
            f"बहुत खराब हवा (AQI {aqi:.0f})। बाहर व्यायाम न करें।",
        ))
    elif aqi is not None and aqi > 150:
        reasons.append(_reason(
            "AQI_UNHEALTHY", "CAUTION",
            f"Unhealthy air (AQI {aqi:.0f}): limit outdoor exertion; elderly and children stay in if possible.",
            f"खराब हवा (AQI {aqi:.0f}): बाहर मेहनत कम करें; बुज़ुर्ग और बच्चे हो सके तो घर में रहें।",
        ))
    elif aqi is not None and aqi > 100:
        reasons.append(_reason(
            "AQI_SENSITIVE", "INFO",
            f"Unhealthy for sensitive groups (AQI {aqi:.0f}): elderly, children and people with breathing problems should limit time outdoors.",
            f"संवेदनशील लोगों के लिए हानिकारक (AQI {aqi:.0f}): बुज़ुर्ग, बच्चे और सांस के मरीज़ बाहर कम समय बिताएं।",
        ))

    level = max((r["level"] for r in reasons if r["level"] in LEVELS), key=LEVELS.index, default="SAFE")
    if not reasons and weather:
        reasons.append(_reason(
            "NO_MAJOR_RISKS", "INFO",
            "No major winter risks right now.",
            "अभी सर्दी से जुड़ा कोई बड़ा खतरा नहीं है।",
        ))
    cold_night = low is not None and low <= 10
    return {
        "level": level,
        "reasons": reasons,
        "tip": HEATER_TIP if hour >= 18 or hour < 8 or cold_night else None,
        "cta": COLD_CTA if cold_night else [],
    }
