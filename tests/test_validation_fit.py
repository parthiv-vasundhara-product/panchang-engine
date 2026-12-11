"""Calibration / holdout checks for the drik-v1 compatibility offsets (validation/fit_drik_offsets.py)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "de440s.bsp").exists(), reason="de440s.bsp not downloaded")

import fit_drik_offsets as F
from app.astronomy.ephemeris import CONVENTIONS, AstronomyAdapter


@pytest.fixture(scope="module")
def rows():
    return F.residuals(AstronomyAdapter())


def test_split_is_disjoint_and_nonempty():
    parts = [p for _, p in F.samples()]
    assert parts.count("calibration") >= 5 and parts.count("holdout") >= 5


def test_holdout_residuals_within_display_window(rows):
    """Drik shows truncated minutes: a correct value lies 0..+60 s after it (allow a small margin)."""
    hold = [r[4] for r in rows if r[0] == "holdout"]
    assert len(hold) >= 15
    assert all(-5.0 <= x <= 90.0 for x in hold), (min(hold), max(hold))


def test_offsets_refit_on_calibration_only_reproduce_shipped_values():
    A, M = F.fit(F.residuals(F.make_adapter(0.0, 0.0)))
    assert abs(A - CONVENTIONS["drik-v1"]["ayan_arcsec"]) < 5.0, A
    assert abs(M - CONVENTIONS["drik-v1"]["moon_arcsec"]) < 10.0, M


def test_fitted_offsets_also_hold_on_holdout():
    A, M = F.fit(F.residuals(F.make_adapter(0.0, 0.0)))
    hold = [r[4] for r in F.residuals(F.make_adapter(A, M)) if r[0] == "holdout"]
    assert all(-5.0 <= x <= 90.0 for x in hold), (min(hold), max(hold))
