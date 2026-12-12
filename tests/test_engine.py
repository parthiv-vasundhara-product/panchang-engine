"""Run: .venv\\Scripts\\python -m pytest -q   (from panchang-engine/)"""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.astronomy.ayanamsha import lahiri_mean_ayanamsha_deg
from app.domain.angas import karana_name, tithi_name

IST = ZoneInfo("Asia/Kolkata")
HAS_EPH = (Path(__file__).resolve().parents[1] / "data" / "de440s.bsp").exists()
needs_eph = pytest.mark.skipif(not HAS_EPH, reason="de440s.bsp not downloaded")


# ---- no-ephemeris tests ------------------------------------------------
def test_lahiri_at_j2000():
    # Mean Lahiri ~23.857 deg at J2000 (true ~23.853 = 23deg51'11")
    assert lahiri_mean_ayanamsha_deg(2451545.0) == pytest.approx(23.857, abs=0.002)


def test_lahiri_2024():
    assert lahiri_mean_ayanamsha_deg(2460311.0) == pytest.approx(24.19, abs=0.01)


def test_karana_sequence():
    assert karana_name(0) == "Kimstughna"
    assert [karana_name(i) for i in range(1, 8)] == [
        "Bava", "Balava", "Kaulava", "Taitila", "Gara", "Vanija", "Vishti"]
    assert karana_name(8) == "Bava"
    assert [karana_name(i) for i in (57, 58, 59)] == ["Shakuni", "Chatushpada", "Naga"]


def test_tithi_names():
    assert tithi_name(1) == "Pratipada"
    assert tithi_name(15) == "Purnima"
    assert tithi_name(16) == "Pratipada"
    assert tithi_name(30) == "Amavasya"


# ---- ephemeris tests ---------------------------------------------------
@pytest.fixture(scope="module")
def adapter():
    if not HAS_EPH:
        pytest.skip("de440s.bsp not downloaded")
    from app.astronomy.ephemeris import AstronomyAdapter
    return AstronomyAdapter()


@needs_eph
def test_sun_tropical_longitude_j2000(adapter):
    t = adapter.make_time(datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc))
    lon = adapter._tropical_true_lon_deg(adapter._sun, t)
    assert float(lon) == pytest.approx(280.37, abs=0.05)


@needs_eph
def test_boundary_residual(adapter):
    from app.domain.angas import KINDS, _angle, _signed_diff, segment_at
    inst = datetime(2025, 3, 14, 0, 0, tzinfo=timezone.utc)
    for kind in KINDS:
        seg = segment_at(adapter, kind, inst)
        width = KINDS[kind][0]
        assert seg.starts_at <= inst < seg.ends_at
        end_target = ((seg.index + 1) * width) % 360.0
        a = _angle(adapter, kind, seg.ends_at, 0.0)
        assert abs(float(_signed_diff(a, end_target))) < 1e-4  # deg


@needs_eph
def test_holi_2025_purnima_delhi(adapter):
    # Published Drik Panchang (Delhi): Purnima Mar 13 ~10:35 -> Mar 14 ~12:23 IST
    from app.domain.angas import segment_at
    seg = segment_at(adapter, "tithi", datetime(2025, 3, 14, 6, 0, tzinfo=IST))
    assert seg.name == "Purnima"
    assert abs(seg.starts_at.astimezone(IST) - datetime(2025, 3, 13, 10, 35, tzinfo=IST)) < timedelta(minutes=3)
    assert abs(seg.ends_at.astimezone(IST) - datetime(2025, 3, 14, 12, 23, tzinfo=IST)) < timedelta(minutes=3)


@needs_eph
def test_daily_ahmedabad(adapter):
    from app.domain.daily_panchang import Location, compute_daily
    r = compute_daily(adapter, Location("a", 23.0225, 72.5714, "Asia/Kolkata"), date(2025, 3, 14))
    assert r["sun"]["sunrise"]["status"] == "available"
    assert r["vara"]["name"] == "Friday"
    assert r["tithi"]["atSunrise"]["name"] == "Purnima"


def test_lahiri_epoch_jd_is_1956_03_21():
    from datetime import datetime, timedelta
    from app.astronomy.ayanamsha import LAHIRI_EPOCH_JD_TT
    assert datetime(2000, 1, 1, 12) + timedelta(days=LAHIRI_EPOCH_JD_TT - 2451545.0) == datetime(1956, 3, 21)


# ---- Phase 2: quality-gate invariants ----------------------------------------------------------------
def _day(adapter):
    import copy
    from datetime import date
    from app.domain.daily_panchang import Location, compute_daily
    r = compute_daily(adapter, Location("t", 23.0225, 72.5714, "Asia/Kolkata"), date(2025, 3, 14))
    return copy.deepcopy(r)


def test_gate_accepts_a_good_day(adapter):
    from app.domain.quality import check_daily
    assert check_daily(_day(adapter), adapter) == []


def test_gate_rejects_wrong_tithi_number(adapter):
    from app.domain.quality import check_daily
    r = _day(adapter)
    r["tithi"]["atSunrise"]["number"] = 3
    r["tithi"]["intervals"][0]["number"] = 3
    assert "TITHI_DISAGREES_WITH_LONGITUDES" in check_daily(r, adapter)


def test_gate_rejects_overlap_and_atsunrise_mismatch(adapter):
    from datetime import datetime, timedelta
    from app.domain.quality import check_daily
    r = _day(adapter)
    iv = r["karana"]["intervals"]
    assert len(iv) >= 2
    iv[1]["startsAtUtc"] = (datetime.fromisoformat(iv[0]["endsAtUtc"]) - timedelta(minutes=5)).isoformat()
    assert "KARANA_INTERVAL_GAP" in check_daily(r, adapter)          # overlap is caught by the seam check
    r = _day(adapter)
    r["nakshatra"]["atSunrise"]["endsAtUtc"] = "2000-01-01T00:00:00+00:00"
    assert "NAKSHATRA_ATSUNRISE_MISMATCH" in check_daily(r, adapter)


def test_gate_rejects_bad_event_and_timing(adapter):
    from app.domain.quality import check_daily
    r = _day(adapter)
    r["sun"]["sunset"]["atLocal"] = "not-a-date"
    assert "EVENT_INVALID_SUNSET" in check_daily(r, adapter)
    r = _day(adapter)
    r["timings"][0]["endsAtUtc"] = r["timings"][0]["startsAtUtc"]
    assert any(p.startswith("TIMING_INVALID_") for p in check_daily(r, adapter))


def test_gate_rejects_masa_not_containing_sunrise(adapter):
    from app.domain.quality import check_daily
    r = _day(adapter)
    r["masa"]["monthEndsAtUtc"] = r["masa"]["monthStartsAtUtc"]
    assert "MASA_DOES_NOT_CONTAIN_SUNRISE" in check_daily(r, adapter)


def test_crossing_raises_on_invalid_bracket(adapter):
    from datetime import datetime, timezone
    from app.domain import angas
    base = datetime(2025, 3, 14, 6, tzinfo=timezone.utc)
    a = float(angas._angle(adapter, "tithi", base, 0.0))
    with pytest.raises(RuntimeError):      # target already passed at t0: forward bracket starts past it
        angas._crossing(adapter, "tithi", base, 0.0, (a - 1.0) % 360.0, forward=True)
    with pytest.raises(RuntimeError):      # target still ahead at t0: backward bracket starts before it
        angas._crossing(adapter, "tithi", base, 0.0, (a + 1.0) % 360.0, forward=False)


def test_pada_only_labelled_at_sunrise_on_first_nakshatra_interval(adapter):
    """B1: later intervals were looked up at their own start, so 'padaAtSunrise' was always 1."""
    from datetime import date
    from app.domain.daily_panchang import Location, compute_daily
    # Mumbai 2025-08-16: Krittika then Rohini (Rohini begins after sunrise)
    r = compute_daily(adapter, Location("m", 19.076, 72.8777, "Asia/Kolkata"), date(2025, 8, 16))
    ivs = r["nakshatra"]["intervals"]
    assert len(ivs) >= 2
    assert "padaAtSunrise" in ivs[0]
    assert ivs[0]["padaAtSunrise"] == r["nakshatra"]["atSunrise"]["padaAtSunrise"]
    assert all("padaAtSunrise" not in iv for iv in ivs[1:])


@needs_eph
def test_gate_rejects_non_sequential_anga_number(adapter):
    from app.domain.quality import check_daily
    r = _day(adapter)
    iv = r["tithi"]["intervals"]
    if len(iv) < 2:
        pytest.skip("fixture day has only one tithi interval")
    iv[1]["number"] = (iv[0]["number"] % 30) + 2
    if iv[1]["number"] > 30:
        iv[1]["number"] -= 30
    assert "TITHI_SEQUENCE_INVALID" in check_daily(r, adapter)


@needs_eph
def test_gate_rejects_implausibly_short_anga(adapter):
    from datetime import timedelta
    from app.domain.quality import check_invariants
    r = _day(adapter)
    iv = r["nakshatra"]["intervals"]
    iv[0]["endsAtUtc"] = (datetime.fromisoformat(iv[0]["startsAtUtc"]) + timedelta(minutes=1)).isoformat()
    assert "NAKSHATRA_DURATION_IMPLAUSIBLE" in check_invariants(r, adapter)


@needs_eph
def test_pada_at_sunrise_is_not_repeated_on_later_segments(adapter):
    r = _day(adapter)
    assert "padaAtSunrise" in r["nakshatra"]["atSunrise"]
    # The first interval is the one that contains sunrise and keeps the label; later intervals never carry it.
    assert all("padaAtSunrise" not in x for x in r["nakshatra"]["intervals"][1:])
