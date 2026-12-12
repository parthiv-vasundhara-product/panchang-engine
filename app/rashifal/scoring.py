"""Pure scoring functions for the Moon-sign Gochar engine (ruleset in rules/gochar_v3.json).

Nothing here touches the ephemeris: inputs are already-computed signs, houses and flags, so every function is
deterministic and unit-testable.  The rule set is an UNREVIEWED heuristic (see the JSON `status`).
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

GRAHAS = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu")
CATEGORIES = ("love", "career", "health", "money")
_RULES_PATH = Path(__file__).with_name("rules") / "gochar_v3.json"


@lru_cache(maxsize=1)
def rules() -> dict:
    return json.loads(_RULES_PATH.read_text(encoding="utf-8"))


def round_half_up(x: float) -> int:
    """Consistent rounding (Python's round() rounds half to even: 50.5 -> 50)."""
    return int(math.floor(x + 0.5))


def sign_index(longitude: float) -> int:
    return int(longitude * 12.0 / 360.0) % 12


def house_from(sign: int, natal_sign: int) -> int:
    return ((sign - natal_sign) % 12) + 1


def dignity(graha: str, sign: int) -> str:
    """exalted / own / friend / neutral / enemy / debilitated for the seven visible grahas ('' for nodes)."""
    r = rules()
    if graha not in r["exaltationSign"]:
        return ""
    if r["exaltationSign"][graha] == sign:
        return "exalted"
    if r["debilitationSign"][graha] == sign:
        return "debilitated"
    if sign in r["ownSigns"][graha]:
        return "own"
    lord = r["signLords"][sign]
    if lord in r["naturalFriends"][graha]:
        return "friend"
    if lord in r["naturalEnemies"][graha]:
        return "enemy"
    return "neutral"


def combust_flags(longitudes: dict, retrograde: dict) -> dict:
    """{graha: True} for grahas inside their classical combustion orb of the Sun."""
    c = rules()["combustion"]
    out = {}
    for graha, orb in c["orbDegrees"].items():
        if graha not in longitudes:
            continue
        if retrograde.get(graha):
            orb = c.get("retrogradeOrbDegrees", {}).get(graha, orb)
        sep = abs((longitudes[graha] - longitudes["sun"] + 180.0) % 360.0 - 180.0)
        out[graha] = sep < orb
    return out


def house_value(graha: str, house: int) -> float:
    """Base strength of a graha in a house from the favourable-house table, zero-mean over the 12 houses.

    A graha favourable in k of 12 houses would otherwise bias every score (Saturn k=3 is "bad" 75% of the time,
    Venus k=9 "good" 75%).  Values are chosen so the average over the 12 houses is exactly 0:
    k <= 6: favourable +1, unfavourable -k/(12-k);  k > 6: favourable +(12-k)/k, unfavourable -1.
    """
    table = rules()["favourableHouses"][graha]
    k = len(table)
    if k <= 6:
        fav_value, unfav_value = 1.0, -k / (12.0 - k)
    else:
        fav_value, unfav_value = (12.0 - k) / k, -1.0
    return fav_value if house in table else unfav_value


def vedha_by(graha: str, house: int, houses: dict, self_key: str | None = None) -> str | None:
    """Name of the graha obstructing a favourable transit through its vedha house, or None.

    graha is a table key ('sun'..'saturn' or 'nodes'); self_key is the actual transiting body (rahu/ketu for 'nodes').
    """
    v = rules()["vedha"]
    target = v["pairs"].get(graha, {}).get(str(house))
    if target is None or house not in rules()["favourableHouses"][graha]:
        return None
    me = self_key or graha
    for causer in v["causers"]:
        if causer == me or houses.get(causer) != target:
            continue
        if [me, causer] in v["exceptions"] or [causer, me] in v["exceptions"]:
            continue
        return causer
    return None


def contribution(graha: str, house: int, sign: int, retro: bool, combust: bool, vedha: str | None = None) -> dict:
    """Signed strength in [-1, 1] of one graha's transit, with the factors that produced it."""
    r = rules()
    favourable = house in r["favourableHouses"][graha]
    base = house_value(graha, house)
    if vedha and favourable:
        base *= r["vedha"]["factor"]
    dig = dignity(graha, sign)
    adj = r["dignityAdjustment"].get(dig, 0.0) if dig else 0.0
    value = max(-1.0, min(1.0, base + adj))
    if retro:
        value *= r["retrogradeFactor"]
    if combust:
        value *= r["combustion"]["factor"]
    return {"graha": graha, "house": house, "favourable": favourable, "dignity": dig,
            "retrograde": bool(retro), "combust": bool(combust), "vedhaBy": vedha, "contribution": value}


def aspect_hits(houses: dict) -> list:
    """Experimental Graha Drishti offsets mapped onto whole-sign houses (not Rashi Drishti)."""
    a = rules()["aspects"]
    hits = []
    for graha in GRAHAS:
        for offset in a["houses"].get(graha, []):
            target = (houses[graha] - 1 + offset - 1) % 12 + 1
            hits.append({"from": graha, "toHouse": target, "aspect": offset, "nature": a["nature"].get(graha, 0)})
    return hits


def category_score(category: str, houses: dict, signs: dict, retrograde: dict, combust: dict) -> dict:
    """Score 0-100 for one category plus the drivers (largest weighted contributions)."""
    r = rules()
    weights = r["categoryWeights"][category]
    terms = []
    for graha, w in weights.items():
        if graha == "nodes":
            # Rahu and Ketu are exactly six houses apart: one combined vote, not two.
            cr = contribution("nodes", houses["rahu"], signs["rahu"], False, False,
                              vedha_by("nodes", houses["rahu"], houses, "rahu"))
            ck = contribution("nodes", houses["ketu"], signs["ketu"], False, False,
                              vedha_by("nodes", houses["ketu"], houses, "ketu"))
            value = (cr["contribution"] + ck["contribution"]) / 2.0
            terms.append({"graha": "nodes", "house": houses["rahu"], "favourable": value > 0, "dignity": "",
                          "retrograde": False, "combust": False,
                          "vedhaBy": cr["vedhaBy"] or ck["vedhaBy"], "contribution": value, "weight": w})
        else:
            t = contribution(graha, houses[graha], signs[graha], retrograde.get(graha, False), combust.get(graha, False),
                             vedha_by(graha, houses[graha], houses))
            t["weight"] = w
            terms.append(t)
    total_w = sum(t["weight"] for t in terms)
    base = sum(t["weight"] * t["contribution"] for t in terms) / total_w
    key = set(r["keyHouses"][category])
    a = r["aspects"]
    aspect = sum(h["nature"] * a["weight"] for h in aspect_hits(houses) if h["toHouse"] in key)
    aspect = max(-a["cap"], min(a["cap"], aspect))
    x = max(-1.0, min(1.0, base + aspect))
    s = r["score"]
    score = max(s["min"], min(s["max"], round_half_up(s["centre"] + s["span"] * x)))
    drivers = sorted(terms, key=lambda t: abs(t["weight"] * t["contribution"]), reverse=True)[:3]
    return {"score": score, "base": round(base, 4), "aspectTerm": round(aspect, 4), "drivers": drivers}


def band(score: int) -> int:
    """0 = supportive, 1 = mixed, 2 = challenging."""
    b = rules()["bands"]
    return 0 if score >= b["supportiveMin"] else (2 if score < b["challengingBelow"] else 1)


def saturn_flags(houses: dict) -> list:
    f = rules()["saturnFlags"]
    h = houses["saturn"]
    flags = []
    if h in f["sadeSatiHouses"]:
        flags.append({"type": "sade_sati", "phase": {12: "rising", 1: "peak", 2: "setting"}[h]})
    if h == f["ashtamaHouse"]:
        flags.append({"type": "ashtama_shani"})
    if h in f["kantakaHouses"]:
        flags.append({"type": "kantaka_shani"})
    return flags
