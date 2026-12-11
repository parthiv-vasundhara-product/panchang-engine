"""Regression tests against neutral published references (see validation/reference/).

References show times to the minute and (as measured) truncate seconds, so a correct
engine value lies 0..60 s after the listed time; we allow a small margin on both sides.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "de440s.bsp").exists(),
                                reason="de440s.bsp not downloaded")


@pytest.fixture(scope="module")
def adapter():
    from app.astronomy.ephemeris import AstronomyAdapter
    return AstronomyAdapter(convention="astronomical")


def test_moon_phase_instants_match_timeanddate(adapter):
    """New/quarter/full Moon (= Tithi boundaries 0/7.5/15/22.5) for 2025-2026, 99 events."""
    import compare_moon_phases
    diffs = compare_moon_phases.run(adapter)
    allv = [x for v in diffs.values() for x in v]
    assert len(allv) == 99
    assert all(-3.0 <= x <= 63.0 for x in allv), (min(allv), max(allv))


def test_ahmedabad_moonrise_moonset_march_2025_match_timeanddate(adapter):
    import compare_moon_events
    diffs, missing, extra = compare_moon_events.run(adapter)
    assert not missing and not extra
    allv = diffs["rise"] + diffs["set"]
    assert len(allv) == 60
    assert all(-6.0 <= x <= 66.0 for x in allv), (min(allv), max(allv))
