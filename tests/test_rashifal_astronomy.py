"""Real-ephemeris checks for the Rashifal graha positions (no FakeAdapter).

Reference: Drik Panchang "Sidereal Planetary Positions" page, Ahmedabad, read live on 2026-12-11 with the page clock at
15:48:20 IST (Lahiri / Chitra Paksha, geocentric, mean Rahu/Ketu).  Values are copied from the page, not computed.
Observation (validation, not a guarantee): Drik's positions match this engine best at the page time + ~69 s (about
the 2026 delta-T of 69.1 s), so the main test also checks that shifted instant with a tighter tolerance.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.astronomy.ephemeris import AstronomyAdapter, EphemerisMissingError
from app.rashifal.engine import RASHIS, nakshatra_pada

IST = ZoneInfo("Asia/Kolkata")
PAGE_TIME = datetime(2026, 12, 11, 15, 48, 20, tzinfo=IST)

# sign index, degrees, minutes, seconds, Drik nakshatra, Drik pada, Drik motion
DRIK = {
    "sun":     (7, 25, 8, 23.45, "Jyeshtha", 3, False),
    "moon":    (8, 21, 8, 1.33, "Purva Ashadha", 3, False),
    "mars":    (4, 11, 13, 8.43, "Magha", 4, False),
    "mercury": (7, 13, 29, 34.32, "Anuradha", 4, False),
    "jupiter": (4, 2, 46, 49.70, "Magha", 1, False),
    "venus":   (6, 10, 45, 44.39, "Swati", 2, False),
    "saturn":  (11, 13, 41, 27.19, "Uttara Bhadrapada", 4, False),
    "rahu":    (9, 29, 41, 24.49, "Dhanishtha", 2, True),
    "ketu":    (3, 29, 41, 24.49, "Ashlesha", 4, True),
}


def drik_longitude(name):
    sign, d, m, s = DRIK[name][:4]
    return sign * 30 + d + m / 60 + s / 3600


@pytest.fixture(scope="module")
def adapter():
    try:
        return AstronomyAdapter()
    except EphemerisMissingError:
        pytest.skip("DE440s ephemeris not available")


def arcsec_diff(a, b):
    return ((a - b + 180.0) % 360.0 - 180.0) * 3600.0


def test_nine_grahas_match_drik_at_page_time(adapter):
    pos = adapter.sidereal_planetary_positions(PAGE_TIME)["positions"]
    for name in DRIK:
        tol = 25.0 if name == "moon" else 6.0       # Moon carries the drik-v1 -20" offset
        assert abs(arcsec_diff(pos[name]["longitude"], drik_longitude(name))) < tol, name


def test_non_moon_grahas_match_drik_within_two_arcsec_at_page_time_plus_delta_t(adapter):
    pos = adapter.sidereal_planetary_positions(PAGE_TIME + timedelta(seconds=69.1))["positions"]
    for name in DRIK:
        if name != "moon":
            assert abs(arcsec_diff(pos[name]["longitude"], drik_longitude(name))) < 2.0, name


def test_rashi_nakshatra_pada_and_motion_match_drik(adapter):
    pos = adapter.sidereal_planetary_positions(PAGE_TIME)["positions"]
    for name, (sign, _, _, _, nak, pada, retro) in DRIK.items():
        lon = pos[name]["longitude"]
        assert int(lon // 30) == sign, name
        _, got_nak, got_pada = nakshatra_pada(lon)
        # Drik spells some names differently (Dhanishtha / Dhanishta): compare without the letter h.
        assert (got_nak.lower().replace("h", ""), got_pada) == (nak.lower().replace("h", ""), pada), name
        assert pos[name]["retrograde"] is retro, name


def test_rashifal_sun_and_moon_equal_panchang_sun_and_moon(adapter):
    t = PAGE_TIME.astimezone(timezone.utc)
    sun, moon = adapter.sidereal_longitudes(t)
    pos = adapter.sidereal_planetary_positions(t)["positions"]
    assert abs(float(sun) - pos["sun"]["longitude"]) < 1e-6
    assert abs(float(moon) - pos["moon"]["longitude"]) < 1e-6


def test_rashifal_records_the_convention_and_ayanamsha_value(adapter):
    raw = adapter.sidereal_planetary_positions(PAGE_TIME)
    assert raw["convention"] == "drik-v1" and raw["conventionVersion"] == "1"
    assert abs(raw["ayanamshaDegrees"] - 24.2402) < 1e-3      # Drik prints 24.240193
    assert "drik-v1" in raw["ayanamsha"]


def test_astronomical_convention_is_selectable_and_differs_by_the_ayanamsha_definition():
    try:
        a = AstronomyAdapter(convention="astronomical")
    except EphemerisMissingError:
        pytest.skip("DE440s ephemeris not available")
    raw = a.sidereal_planetary_positions(PAGE_TIME)
    assert raw["convention"] == "astronomical"
    assert abs(raw["ayanamshaDegrees"] - 24.23608) < 1e-4       # mean + nutation, no offset
    assert abs(arcsec_diff(raw["positions"]["saturn"]["longitude"], drik_longitude("saturn")) - 15.3) < 1.0


@pytest.mark.parametrize("lon,expected", [
    (0.0, (1, "Ashwini", 1)),
    (360.0 / 108.0 - 1e-6, (1, "Ashwini", 1)),
    (360.0 / 108.0, (1, "Ashwini", 2)),
    (360.0 / 27.0 - 1e-6, (1, "Ashwini", 4)),
    (360.0 / 27.0, (2, "Bharani", 1)),
    (359.9999999, (27, "Revati", 4)),
    (360.0, (1, "Ashwini", 1)),
])
def test_nakshatra_pada_boundaries(lon, expected):
    assert nakshatra_pada(lon) == expected


def test_sign_names_cover_twelve_signs():
    assert len(RASHIS) == 12
