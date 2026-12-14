"""Deterministic Moon-sign Gochar Rashifal engine.

This is a transparent rule-based prototype, not a claim of scientifically
validated prediction or a substitute for review by a qualified Jyotish expert.
Scores are relative heuristic indices, not probabilities or guarantees.
"""
from __future__ import annotations

from datetime import date, timedelta

from ..domain.angas import NAKSHATRA_NAMES
from . import scoring as S
from .lucky import BASIS as LUCKY_BASIS, lucky_for
from .window import DEFAULT_LATITUDE, DEFAULT_LONGITUDE, day_context, period_context, PERIOD_SAMPLE_HOURS

RASHIS = (
    "aries", "taurus", "gemini", "cancer", "leo", "virgo",
    "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces",
)
LANGUAGES = ("en", "hi", "gu")
PERIODS = ("daily", "weekly", "monthly", "yearly")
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
RULESET_VERSION = S.rules()["version"]
NODES_LABEL = {"en": "Rahu-Ketu", "hi": "राहु-केतु", "gu": "રાહુ-કેતુ"}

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


def _rashi_and_lang(rashi: str, lang: str) -> int:
    if lang not in LANGUAGES:
        raise ValueError("lang must be en, hi or gu")
    return rashi_index(rashi)


def _graha_label(graha: str, lang: str) -> str:
    return NODES_LABEL[lang] if graha == "nodes" else PLANET_NAMES[lang][graha]


def _segment_scores(ctx: dict, natal: int) -> list:
    """Per constant-sign segment: houses, per-category scores (unrounded drivers kept for the dominant one)."""
    out = []
    for seg in ctx["segments"]:
        houses = {g: S.house_from(sign, natal) for g, sign in seg["signs"].items()}
        retrograde = seg.get("retrograde", ctx["retrograde"])
        combust = seg.get("combust", ctx["combust"])
        cats = {c: S.category_score(c, houses, seg["signs"], retrograde, combust) for c in S.CATEGORIES}
        out.append({"seg": seg, "houses": houses, "categories": cats})
    return out


DRIVER_TEXT = {
    "en": {"lead": "Main influences", "house": "house", "supportive": "supportive", "demanding": "needs care",
           "neutral": "neutral", "retrograde": "retrograde", "combust": "combust", "vedha": "obstructed"},
    "hi": {"lead": "मुख्य प्रभाव", "house": "भाव", "supportive": "अनुकूल", "demanding": "सावधानी",
           "neutral": "सामान्य", "retrograde": "वक्री", "combust": "अस्त", "vedha": "वेध"},
    "gu": {"lead": "મુખ્ય પ્રભાવ", "house": "ભાવ", "supportive": "અનુકૂળ", "demanding": "સાવચેતી",
           "neutral": "સામાન્ય", "retrograde": "વક્રી", "combust": "અસ્ત", "vedha": "વેધ"},
}
DRIVER_NEUTRAL_BAND = 0.05  # |contribution| below this reads as neutral, not supportive/demanding


def _driver_summary(drivers: list, lang: str) -> str:
    """One line naming the transits that moved this category most, from the engine's own top drivers.

    Every word comes from the calculation (graha, house from natal Moon, sign of the contribution,
    retrograde / combust / vedha flags); nothing is predicted beyond what the score already says.
    """
    t = DRIVER_TEXT[lang]
    parts = []
    for d in drivers[:2]:
        c = d["contribution"]
        tone = t["supportive"] if c > DRIVER_NEUTRAL_BAND else t["demanding"] if c < -DRIVER_NEUTRAL_BAND else t["neutral"]
        tags = [t[k] for k, on in (("retrograde", d.get("retrograde")), ("combust", d.get("combust")),
                                   ("vedha", d.get("vedhaBy"))) if on]
        parts.append(f"{_graha_label(d['graha'], lang)} · {t['house']} {d['house']} ({', '.join([tone] + tags)})")
    return f"{t['lead']}: " + "; ".join(parts) + "." if parts else ""


def _daily_core(adapter, day: date, index: int, lang: str, timezone_name: str, lat: float, lon: float) -> dict:
    ctx = day_context(adapter, day, timezone_name, lat, lon)
    segs = _segment_scores(ctx, index)
    dominant = max(segs, key=lambda x: x["seg"]["fraction"])
    scores, categories, score_notes = {}, {}, {}
    for category in S.CATEGORIES:
        score = S.round_half_up(sum(x["seg"]["fraction"] * x["categories"][category]["score"] for x in segs))
        band = S.band(score)
        scores[category] = score
        score_notes[category] = NOTES[lang][band]
        d = dominant["categories"][category]
        categories[category] = {
            "score": score,
            "scoreNote": NOTES[lang][band],
            "description": CATEGORY_COPY[lang][category][band],
            "driverSummary": _driver_summary(d["drivers"], lang),
            "drivers": [{**t, "grahaLabel": _graha_label(t["graha"], lang),
                         "contribution": round(t["contribution"], 3)} for t in d["drivers"]],
            "aspectTerm": d["aspectTerm"],
        }
    overall = S.round_half_up(sum(scores.values()) / len(scores))
    return {"ctx": ctx, "segs": segs, "scores": scores, "scoreNotes": score_notes, "categories": categories,
            "overall": overall}


def generate_daily_rashifal(adapter, day: date, rashi: str, lang: str = "en",
                             timezone_name: str = "Asia/Kolkata",
                             lat: float | None = None, lon: float | None = None) -> dict:
    index = _rashi_and_lang(rashi, lang)
    using_default_location = lat is None and lon is None
    lat = DEFAULT_LATITUDE if lat is None else lat
    lon = DEFAULT_LONGITUDE if lon is None else lon
    core = _daily_core(adapter, day, index, lang, timezone_name, lat, lon)
    ctx = core["ctx"]
    transits = _format_transits(ctx["raw"], index, lang)
    start_houses = core["segs"][0]["houses"]
    return {
        "sign": RASHIS[index],
        "signLabel": SIGN_NAMES[lang][index],
        "period": "daily",
        "date": day.isoformat(),
        "language": lang,
        "reading": GENERAL_COPY[lang][S.band(core["overall"])],
        "lucky": lucky_for(index, lang, PLANET_NAMES),
        "overall": core["overall"],
        "scores": core["scores"],
        "scoreNotes": core["scoreNotes"],
        "categories": core["categories"],
        "transits": transits["positions"],
        "window": {
            "basis": ctx["windowBasis"],
            "startsAt": ctx["windowStart"].isoformat(),
            "endsAt": ctx["windowEnd"].isoformat(),
            "timezone": timezone_name, "latitude": lat, "longitude": lon,
            "referenceLocation": "Ahmedabad, India (fixed default)" if using_default_location else "caller-supplied coordinates",
        },
        "segments": [{
            "startsAt": x["seg"]["startsAt"].isoformat(), "endsAt": x["seg"]["endsAt"].isoformat(),
            "fraction": round(x["seg"]["fraction"], 5), "moonHouse": x["houses"]["moon"],
            "houses": x["houses"],
            "retrograde": x["seg"].get("retrograde", ctx["retrograde"]),
            "combust": x["seg"].get("combust", ctx["combust"]),
            "scores": {c: x["categories"][c]["score"] for c in S.CATEGORIES},
        } for x in core["segs"]],
        "ingresses": [{
            "graha": e["graha"], "grahaLabel": _graha_label(e["graha"], lang),
            "fromRashi": RASHIS[e["fromSign"]], "toRashi": RASHIS[e["toSign"]],
            "fromHouse": S.house_from(e["fromSign"], index), "toHouse": S.house_from(e["toSign"], index),
            "at": e["at"].isoformat(),
        } for e in ctx["ingresses"]],
        "flags": S.saturn_flags(start_houses),
        "warnings": list(ctx["warnings"]) + ([
            "No coordinates supplied; using the fixed Ahmedabad reference location for the sunrise boundary."
        ] if using_default_location else []),
        "calculation": {
            "referenceTime": transits["referenceTime"],
            "referenceBasis": ctx["windowBasis"],
            "timezone": timezone_name,
            "houseSystem": "whole-sign houses from natal Moon sign",
            "ayanamsha": transits["ayanamsha"],
            "ayanamshaDegrees": transits["ayanamshaDegrees"],
            "convention": transits["convention"],
            "conventionVersion": transits["conventionVersion"],
            "nodeMethod": transits["nodeMethod"],
            "aggregation": "time-weighted mean of constant-sign segments between sunrise and next sunrise",
            "combustionModel": S.rules()["combustion"]["model"],
            "rulesetVersion": RULESET_VERSION,
            "rulesetStatus": "unreviewed rule set",
            "scoreMeaning": "relative index; not a probability",
            "luckyBasis": LUCKY_BASIS,
        },
    }


def generate_transits(adapter, day: date, timezone_name: str = "Asia/Kolkata", lang: str = "en",
                      lat: float | None = None, lon: float | None = None) -> dict:
    if lang not in LANGUAGES:
        raise ValueError("lang must be en, hi or gu")
    using_default_location = lat is None and lon is None
    ctx = day_context(adapter, day, timezone_name,
                      DEFAULT_LATITUDE if lat is None else lat, DEFAULT_LONGITUDE if lon is None else lon)
    out = _format_transits(ctx["raw"], None, lang)
    out["referenceBasis"] = ctx["windowBasis"]
    out["referenceLocation"] = "Ahmedabad, India (fixed default)" if using_default_location else "caller-supplied coordinates"
    out["warnings"] = list(ctx["warnings"]) + ([
        "No coordinates supplied; using the fixed Ahmedabad reference location for the sunrise boundary."
    ] if using_default_location else [])
    return out


def generate_weekly_rashifal(adapter, day: date, rashi: str, lang: str = "en",
                              timezone_name: str = "Asia/Kolkata",
                              lat: float | None = None, lon: float | None = None) -> dict:
    """Mean of seven daily (sunrise-to-sunrise, time-weighted) readings, Monday through Sunday."""
    index = _rashi_and_lang(rashi, lang)
    using_default_location = lat is None and lon is None
    lat = DEFAULT_LATITUDE if lat is None else lat
    lon = DEFAULT_LONGITUDE if lon is None else lon
    week_start = day - timedelta(days=day.weekday())
    daily = [_daily_core(adapter, week_start + timedelta(days=o), index, lang, timezone_name, lat, lon)
             for o in range(7)]
    scores, categories, score_notes = {}, {}, {}
    for category in S.CATEGORIES:
        score = S.round_half_up(sum(d["scores"][category] for d in daily) / 7)
        band = S.band(score)
        scores[category] = score
        score_notes[category] = NOTES[lang][band]
        categories[category] = {"score": score, "scoreNote": NOTES[lang][band],
                                "description": CATEGORY_COPY[lang][category][band]}
    overall = S.round_half_up(sum(scores.values()) / len(scores))
    return {
        "sign": RASHIS[index],
        "signLabel": SIGN_NAMES[lang][index],
        "period": "weekly",
        "weekStart": week_start.isoformat(),
        "weekEnd": (week_start + timedelta(days=6)).isoformat(),
        "language": lang,
        "reading": GENERAL_COPY[lang][S.band(overall)],
        "lucky": lucky_for(index, lang, PLANET_NAMES),
        "overall": overall,
        "scores": scores,
        "scoreNotes": score_notes,
        "categories": categories,
        "daily": [
            {"date": (week_start + timedelta(days=o)).isoformat(), "overall": d["overall"],
             "scores": d["scores"], "scoreNotes": d["scoreNotes"],
             "moonSigns": sorted({x["seg"]["signs"]["moon"] for x in d["segs"]})}
            for o, d in enumerate(daily)
        ],
        "warnings": sorted({w for d in daily for w in d["ctx"]["warnings"]}) + ([
            "No coordinates supplied; using the fixed Ahmedabad reference location for the sunrise boundary."
        ] if using_default_location else []),
        "window": {
            "referenceLocation": "Ahmedabad, India (fixed default)" if using_default_location else "caller-supplied coordinates",
            "latitude": lat, "longitude": lon, "timezone": timezone_name,
        },
        "calculation": {
            "timezone": timezone_name,
            "referenceBasis": "sunrise",
            "aggregation": "arithmetic mean of seven daily scores (each time-weighted between sunrise and next "
                           "sunrise), Monday through Sunday; half rounds up",
            "houseSystem": "whole-sign houses from natal Moon sign",
            "rulesetVersion": RULESET_VERSION,
            "rulesetStatus": "unreviewed rule set",
            "scoreMeaning": "relative index; not a probability",
            "luckyBasis": LUCKY_BASIS,
        },
    }


def period_bounds(day: date, period: str) -> tuple[date, date]:
    """First and last calendar day of the month or year containing `day`."""
    if period == "monthly":
        first = day.replace(day=1)
        return first, (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    if period == "yearly":
        return date(day.year, 1, 1), date(day.year, 12, 31)
    raise ValueError("period must be monthly or yearly here")


def generate_period_rashifal(adapter, day: date, rashi: str, lang: str, timezone_name: str,
                             lat: float, lon: float, period: str) -> dict:
    """Monthly or yearly Rashifal: one continuous sunrise-to-sunrise window over the whole calendar month/year,
    split at every graha sign change and time-weighted, exactly like a single day but over a longer window."""
    index = _rashi_and_lang(rashi, lang)
    first, last = period_bounds(day, period)
    hours = PERIOD_SAMPLE_HOURS[period]
    ctx = period_context(adapter, first, last, timezone_name, lat, lon, hours)
    segs = _segment_scores(ctx, index)
    scores, categories, score_notes = {}, {}, {}
    for category in S.CATEGORIES:
        score = S.round_half_up(sum(x["seg"]["fraction"] * x["categories"][category]["score"] for x in segs))
        band = S.band(score)
        scores[category] = score
        score_notes[category] = NOTES[lang][band]
        categories[category] = {"score": score, "scoreNote": NOTES[lang][band],
                                "description": CATEGORY_COPY[lang][category][band]}
    overall = S.round_half_up(sum(scores.values()) / len(scores))
    return {
        "sign": RASHIS[index],
        "signLabel": SIGN_NAMES[lang][index],
        "period": period,
        "periodStart": first.isoformat(),
        "periodEnd": last.isoformat(),
        "language": lang,
        "reading": GENERAL_COPY[lang][S.band(overall)],
        "lucky": lucky_for(index, lang, PLANET_NAMES),
        "overall": overall,
        "scores": scores,
        "scoreNotes": score_notes,
        "categories": categories,
        # Slow-graha sign changes only (the Moon changes sign about every 2.25 days, which would drown the list).
        "ingresses": [{
            "graha": e["graha"], "grahaLabel": _graha_label(e["graha"], lang),
            "fromRashi": RASHIS[e["fromSign"]], "toRashi": RASHIS[e["toSign"]],
            "fromHouse": S.house_from(e["fromSign"], index), "toHouse": S.house_from(e["toSign"], index),
            "at": e["at"].isoformat(),
        } for e in ctx["ingresses"] if e["graha"] != "moon"],
        "warnings": list(ctx["warnings"]),
        "window": {
            "basis": ctx["windowBasis"],
            "startsAt": ctx["windowStart"].isoformat(),
            "endsAt": ctx["windowEnd"].isoformat(),
            "timezone": timezone_name, "latitude": lat, "longitude": lon,
        },
        "calculation": {
            "timezone": timezone_name,
            "referenceBasis": ctx["windowBasis"],
            "aggregation": f"time-weighted mean over one continuous sunrise-to-sunrise window covering the whole "
                           f"calendar {'month' if period == 'monthly' else 'year'}, split at every graha sign change "
                           f"(sign changes sampled every {hours} hours, each refined by bisection); half rounds up",
            "houseSystem": "whole-sign houses from natal Moon sign",
            "rulesetVersion": RULESET_VERSION,
            "rulesetStatus": "unreviewed rule set",
            "scoreMeaning": "relative index; not a probability",
            "luckyBasis": LUCKY_BASIS,
        },
    }
