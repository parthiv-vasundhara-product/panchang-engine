"""Anga boundary, wraparound, timezone/DST and no-event edge cases."""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "de440s.bsp").exists(), reason="de440s.bsp not downloaded")

from app.astronomy.ephemeris import AstronomyAdapter
from app.domain import angas
from app.domain.daily_panchang import Location, compute_daily
from app.domain.quality import check_daily

UTC = timezone.utc
MS = timedelta(milliseconds=1)


@pytest.fixture(scope="module")
def adapter():
    return AstronomyAdapter()


@pytest.mark.parametrize("kind,width", [("tithi", 12.0), ("karana", 6.0), ("nakshatra", 360 / 27), ("yoga", 360 / 27)])
def test_one_millisecond_either_side_of_a_boundary(adapter, kind, width):
    t0 = datetime(2025, 3, 14, 6, tzinfo=UTC)
    seg = angas.segment_at(adapter, kind, t0)
    b = seg.ends_at
    before, after = angas.segment_at(adapter, kind, b - MS), angas.segment_at(adapter, kind, b + MS)
    assert before.index == seg.index
    assert after.index == (seg.index + 1) % int(round(360 / width))
    assert abs((before.ends_at - after.starts_at).total_seconds()) < 0.01     # same boundary, both sides


@pytest.mark.parametrize("kind,count", [("tithi", 30), ("karana", 60), ("nakshatra", 27), ("yoga", 27)])
def test_wraparound_at_zero_degrees(adapter, kind, count):
    """The angle crossing 0/360 deg: last segment (index count-1) -> first segment (index 0)."""
    start = datetime(2025, 1, 1, tzinfo=UTC)
    last = next(x for x in angas.segments_between(adapter, kind, start, start + timedelta(days=40))
                if x.index == count - 1)
    b = last.ends_at                       # the instant the angle wraps past 360 -> 0
    assert angas.segment_at(adapter, kind, b - 10 * MS).index == count - 1
    assert angas.segment_at(adapter, kind, b + 10 * MS).index == 0


def test_boundary_exactly_at_window_start_belongs_to_new_segment(adapter):
    seg = angas.segment_at(adapter, "tithi", datetime(2025, 3, 14, 6, tzinfo=UTC))
    segs = angas.segments_between(adapter, "tithi", seg.ends_at + MS, seg.ends_at + timedelta(hours=1))
    assert len(segs) == 1 and segs[0].index == (seg.index + 1) % 30


def test_segment_starting_before_and_spanning_window(adapter):
    start = datetime(2025, 3, 14, 6, tzinfo=UTC)
    seg = angas.segment_at(adapter, "nakshatra", start)
    inside = angas.segments_between(adapter, "nakshatra", start, start + timedelta(minutes=10))
    assert len(inside) == 1 and inside[0].starts_at < start < inside[0].ends_at
    assert inside[0].index == seg.index


def test_multiple_anga_changes_in_one_day_are_contiguous(adapter):
    loc = Location("ahd", 23.0225, 72.5714, "Asia/Kolkata")
    r = compute_daily(adapter, loc, date(2025, 3, 14))
    assert len(r["karana"]["intervals"]) >= 2
    for kind in ("tithi", "karana", "nakshatra", "yoga"):
        iv = r[kind]["intervals"]
        for a, b in zip(iv, iv[1:]):
            assert abs((datetime.fromisoformat(b["startsAtUtc"]) - datetime.fromisoformat(a["endsAtUtc"])).total_seconds()) < 1.0


# ---- timezones / DST / date line / no-event -----------------------------------------------------------
NY = Location("ny", 40.7128, -74.0060, "America/New_York")


def test_dst_spring_forward_day_uses_correct_offsets(adapter):
    for d, off in ((date(2025, 3, 8), "-05:00"), (date(2025, 3, 9), "-04:00"), (date(2025, 11, 1), "-04:00"),
                   (date(2025, 11, 2), "-05:00")):
        r = compute_daily(adapter, NY, d)
        assert r["sun"]["sunrise"]["atLocal"].endswith(off), (d, r["sun"]["sunrise"]["atLocal"])
        assert datetime.fromisoformat(r["sun"]["sunrise"]["atLocal"]).date() == d
        assert check_daily(r, adapter) == []
        # local conversion happens after the UTC instant: both describe the same moment
        assert (datetime.fromisoformat(r["sun"]["sunrise"]["atLocal"])
                == datetime.fromisoformat(r["sun"]["sunrise"]["atUtc"]))


@pytest.mark.parametrize("loc,d", [
    (Location("kiritimati", 1.87, -157.4, "Pacific/Kiritimati"), date(2025, 6, 1)),     # UTC+14
    (Location("pago", -14.2756, -170.702, "Pacific/Pago_Pago"), date(2025, 6, 1)),      # UTC-11
    (Location("auckland", -36.85, 174.76, "Pacific/Auckland"), date(2025, 4, 6)),       # DST ends
])
def test_date_line_and_extreme_offsets_keep_the_local_date(adapter, loc, d):
    r = compute_daily(adapter, loc, d)
    assert datetime.fromisoformat(r["sun"]["sunrise"]["atLocal"]).date() == d
    assert check_daily(r, adapter) == []


def test_polar_day_has_no_sunrise_and_is_not_published(adapter):
    r = compute_daily(adapter, Location("tromso", 69.6492, 18.9553, "Europe/Oslo"), date(2025, 6, 21))
    assert r["sun"]["sunrise"]["status"] == "unavailable"
    assert any("sunrise unavailable" in w for w in r["warnings"])
    assert check_daily(r, adapter) == ["SUNRISE_UNAVAILABLE"]


def test_high_elevation_sunrise_is_earlier_than_sea_level(adapter):
    sea = compute_daily(adapter, Location("leh0", 34.1526, 77.5771, "Asia/Kolkata", 0.0), date(2025, 6, 1))
    high = compute_daily(adapter, Location("leh", 34.1526, 77.5771, "Asia/Kolkata", 3500.0), date(2025, 6, 1))
    assert high["sun"]["sunrise"]["atUtc"] <= sea["sun"]["sunrise"]["atUtc"]
