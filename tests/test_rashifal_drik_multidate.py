"""Engine vs Drik sidereal positions at matching timestamps on 29 dates (2025-2030), incl. sign ingress days and
retrograde stations. Reference: validation/reference/drik_positions_multi.txt (read from Drik, Ahmedabad)."""
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.astronomy.ephemeris import AstronomyAdapter, EphemerisMissingError
from app.rashifal import scoring as S

IST = ZoneInfo("Asia/Kolkata")
GRAHAS = S.GRAHAS
FILE = Path(__file__).resolve().parents[1] / "validation" / "reference" / "drik_positions_multi.txt"
DELTA_T_SHIFT_S = 69.0          # Drik's positions page behaves as if evaluated ~ DeltaT seconds later (hypothesis)


def load():
    rows = []
    for line in FILE.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        p = line.split()
        d, m, y = map(int, p[0].split("/"))
        t = datetime(y, m, d, 16, int(p[1][:2]), int(p[1][2:]), tzinfo=IST)
        ref = {}
        for g, v in zip(GRAHAS, p[2:]):
            ref[g] = (int("".join(c for c in v if c.isdigit())), "R" in v, "C" in v)
        rows.append((p[0], t, ref))
    return rows


ROWS = load()


@pytest.fixture(scope="module")
def adapter():
    try:
        return AstronomyAdapter()
    except EphemerisMissingError:
        pytest.skip("DE440s ephemeris not available")


def diff_arcsec(engine_deg, ref_arcsec):
    return ((engine_deg * 3600 - ref_arcsec + 648000) % 1296000) - 648000


@pytest.mark.parametrize("date,t,ref", ROWS, ids=[r[0] for r in ROWS])
def test_positions_match_drik_at_the_label_time(adapter, date, t, ref):
    pos = adapter.sidereal_planetary_positions(t)["positions"]
    for g in GRAHAS:
        tol = 30.0 if g == "moon" else 8.0
        assert abs(diff_arcsec(pos[g]["longitude"], ref[g][0])) <= tol, (date, g)
        assert S.sign_index(pos[g]["longitude"]) == S.sign_index(ref[g][0] / 3600.0), (date, g)
        if g not in ("rahu", "ketu"):
            assert pos[g]["retrograde"] == ref[g][1], (date, g, "motion")


@pytest.mark.parametrize("date,t,ref", ROWS, ids=[r[0] for r in ROWS])
def test_non_moon_positions_agree_within_two_arcsec_at_the_deltat_shifted_time(adapter, date, t, ref):
    pos = adapter.sidereal_planetary_positions(t + timedelta(seconds=DELTA_T_SHIFT_S))["positions"]
    for g in GRAHAS:
        if g == "moon":
            continue
        assert abs(diff_arcsec(pos[g]["longitude"], ref[g][0])) <= 2.5, (date, g)   # 1" DMS truncation + noise
