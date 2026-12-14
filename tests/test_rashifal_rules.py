from datetime import date
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rashifal_fakes import FakeAdapter  # noqa: E402

from app.rashifal.engine import (
    LANGUAGES, RASHIS, RULESET_VERSION, generate_daily_rashifal,
    generate_transits, rashi_index,
)


@pytest.mark.parametrize("rashi,index", [(name, i) for i, name in enumerate(RASHIS)])
def test_all_twelve_moon_signs_are_supported(rashi, index):
    assert rashi_index(rashi) == index
    result = generate_daily_rashifal(FakeAdapter(), date(2026, 12, 11), rashi)
    assert result["sign"] == rashi
    assert set(result["categories"]) == {"love", "career", "health", "money"}


def test_daily_payload_has_all_nine_grahas_and_three_languages():
    adapter = FakeAdapter()
    for lang in LANGUAGES:
        result = generate_daily_rashifal(adapter, date(2026, 12, 11), "virgo", lang)
        assert len(result["transits"]) == 9
        assert set(result["scores"]) == {"love", "career", "health", "money"}
        assert all(0 <= score <= 100 for score in result["scores"].values())
        assert result["language"] == lang
        assert result["calculation"]["rulesetVersion"] == RULESET_VERSION


def test_invalid_rashi_and_language_are_rejected():
    with pytest.raises(ValueError):
        rashi_index("ophiuchus")
    with pytest.raises(ValueError):
        generate_daily_rashifal(FakeAdapter(), date(2026, 12, 11), "virgo", "fr")


def test_house_calculation_wraps_around_sign_boundary():
    result = generate_daily_rashifal(FakeAdapter(), date(2026, 12, 11), "pisces")
    houses = {item["graha"]: item["houseFromMoon"] for item in result["transits"]}
    assert houses["sun"] == 2
    assert houses["moon"] == 10


def test_transits_endpoint_payload_is_independent_of_rashi():
    result = generate_transits(FakeAdapter(), date(2026, 12, 11), lang="gu")
    assert len(result["positions"]) == 9
    assert result["positions"][0]["grahaLabel"]


def test_descriptions_are_category_specific_and_health_is_non_diagnostic():
    result = generate_daily_rashifal(FakeAdapter(), date(2026, 12, 11), "virgo", "en")
    descriptions = [item["description"] for item in result["categories"].values()]
    assert len(set(descriptions)) == 4
    assert "not medical advice" in result["categories"]["health"]["description"]


def test_transits_expose_nakshatra_pada_and_convention_metadata():
    result = generate_transits(FakeAdapter(), date(2026, 12, 11))
    for item in result["positions"]:
        assert 1 <= item["nakshatraNumber"] <= 27
        assert item["nakshatra"]
        assert item["pada"] in (1, 2, 3, 4)
    sun = next(item for item in result["positions"] if item["graha"] == "sun")
    assert (sun["nakshatra"], sun["pada"]) == ("Ashwini", 4)      # fixture longitude 10 degrees


# ---- per-category driver summary (derived from the engine's own top drivers) ----
from app.rashifal.engine import _driver_summary  # noqa: E402


def _drv(graha, house, contribution, **extra):
    return {"graha": graha, "house": house, "contribution": contribution, **extra}


def test_driver_summary_names_graha_house_and_tone():
    text = _driver_summary([_drv("venus", 2, 0.6), _drv("mercury", 3, -0.4)], "en")
    assert text == "Main influences: Venus · house 2 (supportive); Mercury · house 3 (needs care)."


def test_driver_summary_flags_retrograde_combust_vedha_and_neutral():
    text = _driver_summary([_drv("saturn", 7, 0.01, retrograde=True, combust=True, vedhaBy="sun")], "en")
    assert "(neutral, retrograde, combust, obstructed)" in text


def test_driver_summary_uses_only_top_two_and_handles_empty():
    three = [_drv("sun", 1, 0.5), _drv("moon", 2, 0.4), _drv("mars", 3, 0.3)]
    assert "Mars" not in _driver_summary(three, "en")
    assert _driver_summary([], "en") == ""


@pytest.mark.parametrize("lang", LANGUAGES)
def test_daily_categories_carry_a_driver_summary_in_each_language(lang):
    result = generate_daily_rashifal(FakeAdapter(), date(2026, 12, 11), "virgo", lang)
    for category, body in result["categories"].items():
        summary = body["driverSummary"]
        assert summary and summary.endswith(".")
        top = body["drivers"][0]
        assert top["grahaLabel"] in summary and f"{top['house']}" in summary
        # No Latin letters in hi/gu output: the line is fully localised.
        if lang != "en":
            assert not any("a" <= ch.lower() <= "z" for ch in summary)


# ---- monthly / yearly generator ----
from app.rashifal.engine import PERIODS, generate_period_rashifal, period_bounds  # noqa: E402


def test_periods_constant_lists_the_four_periods():
    assert PERIODS == ("daily", "weekly", "monthly", "yearly")


@pytest.mark.parametrize("period", ["monthly", "yearly"])
def test_static_sky_gives_the_same_score_for_every_period(period):
    # Fixed longitudes: the daily score must equal the monthly/yearly time-weighted score.
    adapter = FakeAdapter()
    daily = generate_daily_rashifal(adapter, date(2026, 12, 11), "virgo", "en", "Asia/Kolkata", 23.0225, 72.5714)
    longer = generate_period_rashifal(adapter, date(2026, 12, 11), "virgo", "en", "Asia/Kolkata", 23.0225, 72.5714, period)
    assert longer["scores"] == daily["scores"]
    assert longer["ingresses"] == []          # static sky: no slow-graha sign changes


def test_period_with_moving_grahas_lists_slow_ingresses_but_never_the_moon():
    adapter = FakeAdapter(motion={"moon": 13.2, "mars": 0.5, "sun": 1.0})
    out = generate_period_rashifal(adapter, date(2026, 12, 11), "virgo", "en", "Asia/Kolkata", 23.0225, 72.5714, "monthly")
    grahas = {e["graha"] for e in out["ingresses"]}
    assert grahas and "moon" not in grahas
    assert all(1 <= e["fromHouse"] <= 12 and 1 <= e["toHouse"] <= 12 for e in out["ingresses"])
    assert all(5 <= v <= 95 for v in out["scores"].values())


def test_period_bounds():
    assert period_bounds(date(2024, 2, 5), "monthly") == (date(2024, 2, 1), date(2024, 2, 29))
    assert period_bounds(date(2026, 12, 31), "monthly") == (date(2026, 12, 1), date(2026, 12, 31))
    assert period_bounds(date(2026, 6, 15), "yearly") == (date(2026, 1, 1), date(2026, 12, 31))
    with pytest.raises(ValueError):
        period_bounds(date(2026, 6, 15), "daily")


@pytest.mark.parametrize("lang", LANGUAGES)
def test_period_output_is_localised(lang):
    out = generate_period_rashifal(FakeAdapter(), date(2026, 12, 11), "virgo", lang, "Asia/Kolkata", 23.0225, 72.5714, "monthly")
    assert out["language"] == lang and out["signLabel"]
    assert all(v["description"] for v in out["categories"].values())
