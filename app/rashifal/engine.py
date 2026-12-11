"""Deterministic experimental Moon-sign Gochar Rashifal engine.

This is a transparent rule-based prototype, not a claim of scientifically
validated prediction or a substitute for review by a qualified Jyotish expert.
Scores are relative heuristic indices, not probabilities or guarantees.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..domain.angas import NAKSHATRA_NAMES

RASHIS = (
    "aries", "taurus", "gemini", "cancer", "leo", "virgo",
    "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces",
)
LANGUAGES = ("en", "hi", "gu")
SIGN_NAMES = {
    "en": ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"),
    "hi": ("मेष", "वृषभ", "मिथुन", "कर्क", "सिंह", "कन्या", "तुला", "वृश्चिक", "धनु", "मकर", "कुंभ", "मीन"),
    "gu": ("મેષ", "વૃષભ", "મિથુન", "કર્ક", "સિંહ", "કન્યા", "તુલા", "વૃશ્ચિક", "ધનુ", "મકર", "કુંભ", "મીન"),
}
PLANET_NAMES = {
    "en": {"sun":"Sun","moon":"Moon","mars":"Mars","mercury":"Mercury","jupiter":"Jupiter","venus":"Venus","saturn":"Saturn","rahu":"Rahu","ketu":"Ketu"},
    "hi": {"sun":"सूर्य","moon":"चंद्र","mars":"मंगल","mercury":"बुध","jupiter":"गुरु","venus":"शुक्र","saturn":"शनि","rahu":"राहु","ketu":"केतु"},
    "gu": {"sun":"સૂર્ય","moon":"ચંદ્ર","mars":"મંગળ","mercury":"બુધ","jupiter":"ગુરુ","venus":"શુક્ર","saturn":"શનિ","rahu":"રાહુ","ketu":"કેતુ"},
}
RULESET_VERSION = "gochar-experimental-1.0.0"

# For each category and graha: (favourable houses, challenging houses, weight).
# These are explicit prototype heuristics and must be reviewed before production.
RULES = {
    "love": {
        "venus": ((1,2,5,7,9,11),(6,8,12),5), "jupiter": ((2,5,7,9,11),(6,8,12),3),
        "moon": ((1,3,5,7,9,11),(6,8,12),2), "mars": ((3,6,10,11),(1,4,7,8,12),2),
        "saturn": ((3,6,10,11),(1,4,7,8,12),1),
        "rahu": ((3,6,10,11),(5,7,8,12),1), "ketu": ((3,6,10,11),(5,7,8,12),1),
    },
    "career": {
        "sun": ((3,6,10,11),(4,7,8,12),3), "saturn": ((3,6,10,11),(1,4,8,12),4),
        "mercury": ((2,3,6,10,11),(5,8,12),3), "jupiter": ((2,5,9,10,11),(6,8,12),3),
        "mars": ((3,6,10,11),(1,4,8,12),2),
        "rahu": ((3,6,10,11),(5,7,8,12),1), "ketu": ((3,6,10,11),(5,7,8,12),1),
    },
    "health": {
        "sun": ((1,3,6,10,11),(4,7,8,12),2), "moon": ((1,4,5,9,11),(6,8,12),2),
        "mars": ((3,6,10,11),(1,4,8,12),2), "saturn": ((3,6,10,11),(1,4,8,12),3),
        "jupiter": ((1,5,9,11),(6,8,12),1),
        "rahu": ((3,6,10,11),(1,5,8,12),1), "ketu": ((3,6,10,11),(1,5,8,12),1),
    },
    "money": {
        "jupiter": ((2,5,9,11),(6,8,12),4), "venus": ((2,5,9,11),(6,8,12),3),
        "mercury": ((2,3,6,10,11),(5,8,12),3), "saturn": ((2,3,6,10,11),(5,8,12),2),
        "sun": ((2,6,10,11),(5,8,12),1),
        "rahu": ((3,6,10,11),(2,5,8,12),1), "ketu": ((3,6,10,11),(2,5,8,12),1),
    },
}
CATEGORY_COPY = {
    "en": {
        "love": ("Relationships and cooperation may feel easier. Make room for honest conversation and shared plans.", "Keep expectations balanced; patience and clear communication can help avoid small misunderstandings.", "Avoid rushing emotional decisions. Give important conversations time and space."),
        "career": ("A constructive day for taking initiative, organising priorities and following through on important work.", "Progress may be gradual. Focus on practical priorities, careful communication and steady execution.", "Reduce avoidable pressure and double-check commitments before taking action."),
        "health": ("Use the day to support your wellbeing with regular rest, balanced routines and sensible pacing.", "Keep a steady routine and avoid overloading your schedule. This is general wellbeing guidance, not medical advice.", "Prioritise rest and moderation. Astrology cannot assess or diagnose a health condition."),
        "money": ("A comparatively supportive time to review plans and make considered financial decisions.", "Prefer budgeting and careful review over impulsive purchases or speculative decisions.", "Be conservative with spending and verify details before making financial commitments."),
    },
    "hi": {
        "love": ("रिश्तों और सहयोग के लिए दिन अनुकूल रह सकता है। खुलकर बातचीत करें और साझा योजनाओं को समय दें।", "अपेक्षाएँ संतुलित रखें। धैर्य और स्पष्ट संवाद छोटी गलतफहमियों से बचा सकते हैं।", "भावनात्मक निर्णय जल्दबाज़ी में न लें। महत्वपूर्ण बातचीत को समय दें।"),
        "career": ("काम में पहल करने, प्राथमिकताएँ व्यवस्थित करने और ज़िम्मेदारियाँ पूरी करने के लिए दिन सहायक रह सकता है।", "प्रगति धीरे हो सकती है। व्यावहारिक प्राथमिकताओं और स्पष्ट संवाद पर ध्यान दें।", "अनावश्यक दबाव कम रखें और कोई कदम उठाने से पहले प्रतिबद्धताएँ जाँच लें।"),
        "health": ("नियमित आराम, संतुलित दिनचर्या और उचित गति से अपनी सेहत का ध्यान रखें।", "दिनचर्या स्थिर रखें और काम का अत्यधिक बोझ न लें। यह सामान्य कल्याण संबंधी सुझाव है, चिकित्सकीय सलाह नहीं।", "आराम और संयम को प्राथमिकता दें। ज्योतिष किसी स्वास्थ्य समस्या का निदान नहीं कर सकता।"),
        "money": ("वित्तीय योजनाओं की समीक्षा और सोच-समझकर निर्णय लेने के लिए समय अपेक्षाकृत अनुकूल रह सकता है।", "जल्दबाज़ी में खरीदारी या जोखिम लेने के बजाय बजट और विवरण जाँचें।", "खर्च में सावधानी रखें और वित्तीय प्रतिबद्धता से पहले सभी विवरण सत्यापित करें।"),
    },
    "gu": {
        "love": ("સંબંધો અને સહકાર માટે દિવસ અનુકૂળ રહી શકે છે. ખુલ્લી વાતચીત કરો અને સહિયારી યોજનાઓને સમય આપો.", "અપેક્ષાઓ સંતુલિત રાખો. ધીરજ અને સ્પષ્ટ વાતચીત નાની ગેરસમજ ટાળી શકે છે.", "લાગણીસભર નિર્ણયો ઉતાવળમાં ન લો. મહત્વપૂર્ણ વાતચીત માટે સમય આપો."),
        "career": ("કામમાં પહેલ કરવા, પ્રાથમિકતાઓ ગોઠવવા અને જવાબદારીઓ પૂર્ણ કરવા દિવસ સહાયક રહી શકે છે.", "પ્રગતિ ધીમી હોઈ શકે છે. વ્યવહારુ પ્રાથમિકતાઓ અને સ્પષ્ટ સંવાદ પર ધ્યાન આપો.", "બિનજરૂરી દબાણ ઘટાડો અને પગલું ભરતા પહેલાં જવાબદારીઓ ફરી તપાસો."),
        "health": ("નિયમિત આરામ, સંતુલિત દિનચર્યા અને યોગ્ય ગતિથી સુખાકારીનું ધ્યાન રાખો.", "દિનચર્યા સ્થિર રાખો અને કામનો અતિરેક ટાળો. આ સામાન્ય સુખાકારી સૂચન છે, તબીબી સલાહ નથી.", "આરામ અને સંયમને પ્રાથમિકતા આપો. જ્યોતિષ કોઈ આરોગ્ય સમસ્યાનું નિદાન કરી શકતું નથી."),
        "money": ("આર્થિક યોજનાઓની સમીક્ષા અને વિચારપૂર્વક નિર્ણય લેવા માટે સમય પ્રમાણમાં અનુકૂળ રહી શકે છે.", "ઉતાવળની ખરીદી કે જોખમ કરતાં બજેટ અને વિગતો તપાસવાનું પસંદ કરો.", "ખર્ચમાં સાવચેતી રાખો અને નાણાકીય પ્રતિબદ્ધતા પહેલાં વિગતો ચકાસો."),
    },
}
NOTES = {
    "en": ("Supportive", "Mixed", "Challenging"),
    "hi": ("अनुकूल", "मिश्रित", "सावधानी"),
    "gu": ("અનુકૂળ", "મિશ્ર", "સાવચેતી"),
}
GENERAL_COPY = {
    "en": ("Overall, the transit pattern looks comparatively supportive. Keep plans practical and communicate clearly.", "The day may bring a blend of supportive and demanding themes. Take a balanced, measured approach.", "Some themes may require extra patience. Avoid rushed decisions and focus on what you can control."),
    "hi": ("कुल मिलाकर गोचर अपेक्षाकृत अनुकूल संकेत देता है। योजनाएँ व्यावहारिक रखें और स्पष्ट संवाद करें।", "दिन में अनुकूल और चुनौतीपूर्ण, दोनों तरह के संकेत हो सकते हैं। संतुलित दृष्टिकोण रखें।", "कुछ मामलों में अतिरिक्त धैर्य रखें। जल्दबाज़ी से बचें और अपने नियंत्रण वाली बातों पर ध्यान दें।"),
    "gu": ("એકંદરે ગ્રહગોચર પ્રમાણમાં અનુકૂળ સંકેત આપે છે. યોજનાઓ વ્યવહારુ રાખો અને સ્પષ્ટ વાતચીત કરો.", "દિવસમાં અનુકૂળ અને પડકારજનક બંને પ્રકારના સંકેતો હોઈ શકે છે. સંતુલિત અભિગમ રાખો.", "કેટલીક બાબતોમાં વધારાની ધીરજ રાખો. ઉતાવળ ટાળો અને તમારા નિયંત્રણમાં હોય તેના પર ધ્યાન આપો."),
}


def rashi_index(value: str) -> int:
    key = value.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {"mesha":"aries","vrishabha":"taurus","mithuna":"gemini","karka":"cancer","simha":"leo","kanya":"virgo","tula":"libra","vrischika":"scorpio","dhanu":"sagittarius","makara":"capricorn","kumbha":"aquarius","meena":"pisces"}
    key = aliases.get(key, key)
    if key not in RASHIS:
        raise ValueError("rashi must be one of the 12 supported signs")
    return RASHIS.index(key)


def _score(category: str, houses: dict) -> int:
    total = 50
    for graha, (good, bad, weight) in RULES[category].items():
        house = houses.get(graha)
        if house in good:
            total += weight
        elif house in bad:
            total -= weight
    return max(30, min(90, total))


def _band(score: int) -> int:
    return 0 if score >= 60 else (1 if score >= 45 else 2)


def nakshatra_pada(longitude: float) -> tuple[int, str, int]:
    """(number 1-27, English name, pada 1-4) for a sidereal longitude in degrees."""
    lon = longitude % 360.0
    # multiply first: lon * 27 / 360 is exact at the boundaries where lon // (360 / 27) is not (10 deg // 3.333.. == 2).
    index = int(lon * 27.0 / 360.0) % 27
    pada = int(lon * 108.0 / 360.0) % 4 + 1
    return index + 1, NAKSHATRA_NAMES[index], pada


def _format_transits(raw: dict, natal_rashi_index: int | None = None, lang: str = "en") -> dict:
    output = []
    for graha, item in raw["positions"].items():
        sign_index = int(item["longitude"] // 30) % 12
        house = ((sign_index - natal_rashi_index) % 12) + 1 if natal_rashi_index is not None else None
        nak_number, nak_name, pada = nakshatra_pada(item["longitude"])
        output.append({
            "graha": graha,
            "grahaLabel": PLANET_NAMES[lang][graha],
            "longitude": item["longitude"],
            "rashi": RASHIS[sign_index],
            "rashiLabel": SIGN_NAMES[lang][sign_index],
            "nakshatraNumber": nak_number,
            "nakshatra": nak_name,
            "pada": pada,
            "houseFromMoon": house,
            "speedDegreesPerDay": item["speed"],
            "retrograde": item["retrograde"],
        })
    return {
        "referenceTime": raw["referenceTime"],
        "ayanamsha": raw["ayanamsha"],
        "ayanamshaDegrees": raw.get("ayanamshaDegrees"),
        "convention": raw.get("convention"),
        "conventionVersion": raw.get("conventionVersion"),
        "nodeMethod": raw["nodeMethod"],
        "positions": output,
    }


def generate_daily_rashifal(adapter, day: date, rashi: str, lang: str = "en",
                             timezone_name: str = "Asia/Kolkata") -> dict:
    if lang not in LANGUAGES:
        raise ValueError("lang must be en, hi or gu")
    index = rashi_index(rashi)
    zone = ZoneInfo(timezone_name)
    reference = datetime.combine(day, time(12, 0), tzinfo=zone)
    raw = adapter.sidereal_planetary_positions(reference)
    transit_houses = {
        graha: ((int(item["longitude"] // 30) - index) % 12) + 1
        for graha, item in raw["positions"].items()
    }
    categories = {}
    scores = {}
    score_notes = {}
    for category in ("love", "career", "health", "money"):
        score = _score(category, transit_houses)
        band = _band(score)
        scores[category] = score
        score_notes[category] = NOTES[lang][band]
        categories[category] = {
            "score": score,
            "scoreNote": NOTES[lang][band],
            "description": CATEGORY_COPY[lang][category][band],
        }
    overall = round(sum(scores.values()) / len(scores))
    transits = _format_transits(raw, index, lang)
    return {
        "sign": RASHIS[index],
        "signLabel": SIGN_NAMES[lang][index],
        "period": "daily",
        "date": day.isoformat(),
        "language": lang,
        "reading": GENERAL_COPY[lang][_band(overall)],
        "scores": scores,
        "scoreNotes": score_notes,
        "categories": categories,
        "transits": transits["positions"],
        "calculation": {
            "referenceTime": transits["referenceTime"],
            "timezone": timezone_name,
            "houseSystem": "whole-sign houses from natal Moon sign",
            "ayanamsha": transits["ayanamsha"],
            "ayanamshaDegrees": transits["ayanamshaDegrees"],
            "convention": transits["convention"],
            "conventionVersion": transits["conventionVersion"],
            "nodeMethod": transits["nodeMethod"],
            "rulesetVersion": RULESET_VERSION,
            "scoreMeaning": "experimental relative index; not a probability",
        },
    }


def generate_transits(adapter, day: date, timezone_name: str = "Asia/Kolkata", lang: str = "en") -> dict:
    if lang not in LANGUAGES:
        raise ValueError("lang must be en, hi or gu")
    reference = datetime.combine(day, time(12, 0), tzinfo=ZoneInfo(timezone_name))
    raw = adapter.sidereal_planetary_positions(reference)
    return _format_transits(raw, None, lang)



def generate_weekly_rashifal(adapter, day: date, rashi: str, lang: str = "en",
                              timezone_name: str = "Asia/Kolkata") -> dict:
    """Aggregate seven daily Moon-sign readings, Monday through Sunday."""
    if lang not in LANGUAGES:
        raise ValueError("lang must be en, hi or gu")
    index = rashi_index(rashi)
    week_start = day - timedelta(days=day.weekday())
    daily = [
        generate_daily_rashifal(adapter, week_start + timedelta(days=offset), rashi, lang, timezone_name)
        for offset in range(7)
    ]
    scores = {}
    categories = {}
    score_notes = {}
    for category in ("love", "career", "health", "money"):
        score = round(sum(item["scores"][category] for item in daily) / 7)
        band = _band(score)
        scores[category] = score
        score_notes[category] = NOTES[lang][band]
        categories[category] = {
            "score": score,
            "scoreNote": NOTES[lang][band],
            "description": CATEGORY_COPY[lang][category][band],
        }
    return {
        "sign": RASHIS[index],
        "signLabel": SIGN_NAMES[lang][index],
        "period": "weekly",
        "weekStart": week_start.isoformat(),
        "weekEnd": (week_start + timedelta(days=6)).isoformat(),
        "language": lang,
        "scores": scores,
        "scoreNotes": score_notes,
        "categories": categories,
        "daily": [
            {"date": item["date"], "scores": item["scores"], "scoreNotes": item["scoreNotes"]}
            for item in daily
        ],
        "calculation": {
            "timezone": timezone_name,
            "aggregation": "arithmetic mean of seven daily scores, Monday through Sunday",
            "houseSystem": "whole-sign houses from natal Moon sign",
            "rulesetVersion": RULESET_VERSION,
            "scoreMeaning": "experimental relative index; not a probability",
        },
    }
