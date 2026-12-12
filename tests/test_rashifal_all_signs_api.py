"""Daily and weekly Rashifal API validated for all 12 Rashis x English/Hindi/Gujarati with the REAL ephemeris."""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.astronomy.ephemeris import AstronomyAdapter, EphemerisMissingError
from app.config import Settings
from app.main import create_app
from app.rashifal import scoring as S
from app.rashifal.engine import (
    CATEGORY_COPY, GENERAL_COPY, LANGUAGES, NOTES, PLANET_NAMES, RASHIS, SIGN_NAMES, generate_daily_rashifal,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))

HEADERS = {"X-Internal-Token": "test-token"}
DAY = "2026-12-11"
MOON_INGRESS_DAY = "2026-12-12"        # Moon moves Sagittarius -> Capricorn inside this sunrise window
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
GUJARATI = re.compile(r"[઀-૿]")


@pytest.fixture(scope="module")
def adapter():
    try:
        return AstronomyAdapter()
    except EphemerisMissingError:
        pytest.skip("DE440s ephemeris not available")


@pytest.fixture(scope="module")
def client(adapter):
    db = mongomock.MongoClient(tz_aware=True)["rashifal_all_signs"]
    return TestClient(create_app(Settings(internal_token="test-token"), db=db, adapter=adapter))


def get(client, path, **params):
    if "lat" not in params and "lon" not in params:
        params.update(lat=23.0225, lon=72.5714)
    params.setdefault("timezone", "Asia/Kolkata")
    return client.get(f"/v1/rashifal/{path}", params=params, headers=HEADERS)


def script_ok(lang, text):
    if lang == "hi":
        return bool(DEVANAGARI.search(text)) and not GUJARATI.search(text)
    if lang == "gu":
        return bool(GUJARATI.search(text)) and not DEVANAGARI.search(text)
    return not DEVANAGARI.search(text) and not GUJARATI.search(text)


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("index,rashi", list(enumerate(RASHIS)))
def test_daily_for_every_rashi_and_language(client, index, rashi, lang):
    r = get(client, "daily", rashi=rashi, date=DAY, lang=lang)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["sign"] == rashi and b["signLabel"] == SIGN_NAMES[lang][index] and b["language"] == lang
    assert b["period"] == "daily" and b["date"] == DAY
    assert set(b["scores"]) == set(S.CATEGORIES) == set(b["categories"]) == set(b["scoreNotes"])
    for cat in S.CATEGORIES:
        score = b["scores"][cat]
        band = S.band(score)
        assert isinstance(score, int) and 0 <= score <= 100
        assert b["categories"][cat]["score"] == score
        assert b["scoreNotes"][cat] == NOTES[lang][band] == b["categories"][cat]["scoreNote"]
        assert b["categories"][cat]["description"] == CATEGORY_COPY[lang][cat][band]
        assert 1 <= len(b["categories"][cat]["drivers"]) <= 3
    assert b["reading"] == GENERAL_COPY[lang][S.band(b["overall"])]
    assert len(b["transits"]) == 9 and {t["graha"] for t in b["transits"]} == set(S.GRAHAS)
    for t in b["transits"]:
        assert t["grahaLabel"] == PLANET_NAMES[lang][t["graha"]]
        assert 1 <= t["houseFromMoon"] <= 12 and 1 <= t["nakshatraNumber"] <= 27 and t["pada"] in (1, 2, 3, 4)
    texts = [b["signLabel"], b["reading"], *b["scoreNotes"].values(),
             *(c["description"] for c in b["categories"].values()), *(t["grahaLabel"] for t in b["transits"])]
    assert all(script_ok(lang, x) for x in texts), lang
    assert b["window"]["basis"] == "sunrise"
    assert sum(s["fraction"] for s in b["segments"]) == pytest.approx(1.0, abs=1e-3)
    assert b["calculation"]["convention"] == "drik-v1" and b["calculation"]["nodeMethod"] == "mean"
    assert b["calculation"]["rulesetStatus"].startswith("unreviewed")
    for cat in S.CATEGORIES:        # the stored score equals the fraction-weighted segment scores
        exp = S.round_half_up(sum(s["fraction"] * s["scores"][cat] for s in b["segments"]))
        assert abs(b["scores"][cat] - exp) <= 1                  # fractions are rounded to 5 decimals in the payload


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("index,rashi", list(enumerate(RASHIS)))
def test_weekly_for_every_rashi_and_language(client, index, rashi, lang):
    r = get(client, "weekly", rashi=rashi, date=DAY, lang=lang)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["period"] == "weekly" and b["weekStart"] == "2026-12-07" and b["weekEnd"] == "2026-12-13"
    assert b["sign"] == rashi and b["signLabel"] == SIGN_NAMES[lang][index]
    assert len(b["daily"]) == 7
    for cat in S.CATEGORIES:
        assert b["scores"][cat] == S.round_half_up(sum(d["scores"][cat] for d in b["daily"]) / 7)
        assert b["scoreNotes"][cat] == NOTES[lang][S.band(b["scores"][cat])]
    assert b["overall"] == S.round_half_up(sum(b["scores"].values()) / 4)
    assert b["reading"] == GENERAL_COPY[lang][S.band(b["overall"])]
    assert all(script_ok(lang, x) for x in [b["signLabel"], b["reading"], *b["scoreNotes"].values()])


@pytest.mark.parametrize("rashi", ["aries", "virgo", "pisces"])
def test_weekly_days_equal_the_daily_endpoint_for_the_same_dates(client, rashi):
    w = get(client, "weekly", rashi=rashi, date=DAY).json()
    for d in w["daily"]:
        daily = get(client, "daily", rashi=rashi, date=d["date"]).json()
        assert daily["scores"] == d["scores"] and daily["overall"] == d["overall"]


def test_moon_house_in_transits_matches_the_first_segment_for_every_rashi(client):
    base = get(client, "transits", date=DAY).json()
    moon_sign = int(next(p for p in base["positions"] if p["graha"] == "moon")["longitude"] // 30)
    for index, rashi in enumerate(RASHIS):
        b = get(client, "daily", rashi=rashi, date=DAY).json()
        expected = ((moon_sign - index) % 12) + 1
        assert next(t for t in b["transits"] if t["graha"] == "moon")["houseFromMoon"] == expected
        assert b["segments"][0]["moonHouse"] == expected


def test_a_moon_sign_change_day_is_split_in_two_weighted_segments(client):
    b = get(client, "daily", rashi="virgo", date=MOON_INGRESS_DAY).json()
    assert len(b["segments"]) >= 2
    moons = [i for i in b["ingresses"] if i["graha"] == "moon"]
    assert len(moons) == 1 and moons[0]["fromRashi"] == "sagittarius" and moons[0]["toRashi"] == "capricorn"
    assert moons[0]["fromHouse"] == 4 and moons[0]["toHouse"] == 5
    assert b["segments"][0]["moonHouse"] == 4 and b["segments"][-1]["moonHouse"] == 5
    assert b["window"]["startsAt"] <= moons[0]["at"] <= b["window"]["endsAt"]


def test_reference_location_changes_the_sunrise_window(client):
    a = get(client, "daily", rashi="virgo", date=DAY).json()["window"]
    d = get(client, "daily", rashi="virgo", date=DAY, lat=28.6139, lon=77.209).json()["window"]
    assert a["startsAt"] != d["startsAt"] and d["latitude"] == 28.6139
    assert a["basis"] == d["basis"] == "sunrise"


@pytest.mark.parametrize("params", [
    {"lat": 23.0}, {"lon": 72.0}, {"lat": 95.0, "lon": 72.0}, {"lat": 23.0, "lon": 200.0},
    {"timezone": "Mars/Olympus"}, {"lang": "fr"}, {"rashi": "ophiuchus"},
])
def test_bad_inputs_are_rejected(client, params):
    query = {"rashi": "virgo", "date": DAY, **params}
    assert get(client, "daily", **query).status_code == 422


def test_dates_outside_the_supported_range_are_rejected(client):
    assert get(client, "daily", rashi="virgo", date="1700-01-01").status_code == 400
    assert get(client, "weekly", rashi="virgo", date="2400-01-01").status_code == 400


def test_all_three_bands_occur_and_no_band_dominates_over_a_month(adapter):
    shares = {c: [0, 0, 0] for c in S.CATEGORIES}
    for offset in range(30):
        day = date(2026, 12, 1) + timedelta(days=offset)
        for rashi in RASHIS:
            out = generate_daily_rashifal(adapter, day, rashi)
            for cat in S.CATEGORIES:
                shares[cat][S.band(out["scores"][cat])] += 1
    for cat, (sup, mix, chal) in shares.items():
        total = sup + mix + chal
        assert sup > 0 and mix > 0 and chal > 0, (cat, shares[cat])
        assert max(sup, mix, chal) / total < 0.8, (cat, shares[cat])
