from datetime import date
from types import SimpleNamespace

import pytest

from app.rashifal.engine import (
    LANGUAGES, RASHIS, RULESET_VERSION, generate_daily_rashifal,
    generate_transits, rashi_index,
)


class FakeAdapter:
    def sidereal_planetary_positions(self, instant):
        # One graha in each sign; Rahu/Ketu are opposite. Test fixture only.
        signs = {
            "sun": 10, "moon": 250, "mars": 70, "mercury": 100,
            "jupiter": 130, "venus": 160, "saturn": 190,
            "rahu": 220, "ketu": 40,
        }
        return {
            "referenceTime": instant.isoformat(),
            "ayanamsha": "Lahiri true (test fixture)",
            "nodeMethod": "mean",
            "positions": {
                name: {"longitude": value, "speed": -0.1 if name in ("rahu", "ketu") else 0.5,
                       "retrograde": name in ("rahu", "ketu")}
                for name, value in signs.items()
            },
        }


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
        assert all(30 <= score <= 90 for score in result["scores"].values())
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
