"""Sunrise window, ingress segments and time-weighted daily/weekly scoring (fake adapter, no ephemeris)."""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rashifal_fakes import DEFAULT_LONGITUDES, FakeAdapter  # noqa: E402

from app.rashifal import scoring as S  # noqa: E402
from app.rashifal.engine import generate_daily_rashifal, generate_transits, generate_weekly_rashifal  # noqa: E402
from app.rashifal.window import build_day_context, day_context, find_ingresses, sunrise_window  # noqa: E402

UTC = timezone.utc
LAT, LON = 23.0225, 72.5714
DAY = date(2026, 12, 11)


def moon_crossing_adapter():
    longs = dict(DEFAULT_LONGITUDES, moon=262.0)          # 8 degrees before Capricorn (270)
    return FakeAdapter(longs, motion={"moon": 13.0})      # crosses 270 at 00:00 UTC + 8/13 d = 14:46:09 UTC


def test_window_is_sunrise_to_next_sunrise():
    start, end, basis, warnings = sunrise_window(FakeAdapter(), DAY, "Asia/Kolkata", LAT, LON)
    assert basis == "sunrise" and warnings == []
    assert start == datetime(2026, 12, 11, 1, 0, tzinfo=UTC)          # 06:30 IST
    assert end - start == timedelta(hours=24)


def test_window_falls_back_to_six_local_with_a_warning_when_there_is_no_sunrise():
    class NoSun(FakeAdapter):
        def rise_set(self, *a, **k):
            return []
    start, end, basis, warnings = sunrise_window(NoSun(), DAY, "Asia/Kolkata", LAT, LON)
    assert basis == "fixed-local-time" and warnings
    assert start == datetime(2026, 12, 11, 0, 30, tzinfo=UTC)          # 06:00 IST


def test_fallback_window_uses_next_local_six_am_across_dst():
    class NoSun(FakeAdapter):
        def rise_set(self, *a, **k):
            return []
    start, end, basis, _ = sunrise_window(
        NoSun(), date(2026, 3, 7), "America/New_York", LAT, LON
    )
    from zoneinfo import ZoneInfo
    zone = ZoneInfo("America/New_York")
    assert start.astimezone(zone).hour == 6 and start.astimezone(zone).day == 7
    assert end.astimezone(zone).hour == 6 and end.astimezone(zone).day == 8
    assert end - start == timedelta(hours=23)
    assert basis == "fixed-local-time"


def test_hourly_sampling_finds_retrograde_crossing_and_return_with_same_endpoint_sign():
    import math

    class BoundaryLoopAdapter(FakeAdapter):
        def _lon(self, graha, instant):
            if graha == "mercury":
                origin = datetime(2026, 12, 11, 1, 0, tzinfo=UTC)
                hours = (instant - origin).total_seconds() / 3600
                return (89.8 + 0.4 * math.sin(math.pi * hours / 24)) % 360
            return super()._lon(graha, instant)

    a = BoundaryLoopAdapter()
    start = datetime(2026, 12, 11, 1, 0, tzinfo=UTC)
    end = start + timedelta(hours=24)
    events = [e for e in find_ingresses(a, start, end) if e["graha"] == "mercury"]
    assert len(events) == 2
    assert [(e["fromSign"], e["toSign"]) for e in events] == [(2, 3), (3, 2)]
    assert abs((events[0]["at"] - (start + timedelta(hours=4))).total_seconds()) < 1
    assert abs((events[1]["at"] - (start + timedelta(hours=20))).total_seconds()) < 1


def test_segment_motion_and_combustion_flags_are_evaluated_at_each_midpoint():
    class ChangingMotionAdapter(FakeAdapter):
        def sidereal_planetary_positions(self, instant):
            result = super().sidereal_planetary_positions(instant)
            result["positions"]["sun"]["longitude"] = 100.0
            result["positions"]["mercury"]["longitude"] = 113.0
            result["positions"]["mercury"]["retrograde"] = instant >= datetime(
                2026, 12, 11, 14, 0, tzinfo=UTC
            )
            return result

    ctx = build_day_context(ChangingMotionAdapter(dict(DEFAULT_LONGITUDES, moon=262.0),
                                                  motion={"moon": 13.0}),
                            DAY, "Asia/Kolkata", LAT, LON)
    assert len(ctx["segments"]) == 2
    assert ctx["segments"][0]["retrograde"]["mercury"] is False
    assert ctx["segments"][1]["retrograde"]["mercury"] is True
    assert ctx["segments"][0]["combust"]["mercury"] is True
    assert ctx["segments"][1]["combust"]["mercury"] is False


def test_cache_does_not_merge_distinct_coordinates():
    a = FakeAdapter()
    first = day_context(a, DAY, "Asia/Kolkata", 23.02251, 72.57141)
    second = day_context(a, DAY, "Asia/Kolkata", 23.02254, 72.57144)
    assert first is not second
    assert len(a._rashifal_day_cache) == 2


def test_moon_ingress_is_found_to_the_second_and_splits_the_day():
    a = moon_crossing_adapter()
    start, end, _, _ = sunrise_window(a, DAY, "Asia/Kolkata", LAT, LON)
    ev = find_ingresses(a, start, end)
    assert [e["graha"] for e in ev] == ["moon"]
    expected = datetime(2026, 12, 11, 0, 0, tzinfo=UTC) + timedelta(days=8 / 13)
    assert abs((ev[0]["at"] - expected).total_seconds()) < 1.0
    assert (ev[0]["fromSign"], ev[0]["toSign"]) == (8, 9)
    ctx = build_day_context(a, DAY, "Asia/Kolkata", LAT, LON)
    assert len(ctx["segments"]) == 2
    assert sum(s["fraction"] for s in ctx["segments"]) == pytest.approx(1.0)
    assert ctx["segments"][0]["signs"]["moon"] == 8 and ctx["segments"][1]["signs"]["moon"] == 9


def test_retrograde_re_entry_into_the_previous_sign_is_an_ingress():
    longs = dict(DEFAULT_LONGITUDES, mercury=90.2)
    a = FakeAdapter(longs, motion={"mercury": -0.4})        # 90.2 -> 89.8: Cancer back into Gemini
    start, end, _, _ = sunrise_window(a, DAY, "Asia/Kolkata", LAT, LON)
    ev = [e for e in find_ingresses(a, start, end) if e["graha"] == "mercury"]
    assert len(ev) == 1 and (ev[0]["fromSign"], ev[0]["toSign"]) == (3, 2)


def test_no_ingress_means_one_full_segment():
    ctx = build_day_context(FakeAdapter(), DAY, "Asia/Kolkata", LAT, LON)
    assert len(ctx["segments"]) == 1 and ctx["segments"][0]["fraction"] == pytest.approx(1.0)
    assert ctx["ingresses"] == []


def test_daily_score_is_the_time_weighted_mean_of_the_segment_scores():
    a = moon_crossing_adapter()
    out = generate_daily_rashifal(a, DAY, "virgo")
    assert len(out["segments"]) == 2 and len(out["ingresses"]) == 1
    f0, f1 = out["segments"][0]["fraction"], out["segments"][1]["fraction"]
    assert f0 + f1 == pytest.approx(1.0, abs=1e-4)
    for cat in S.CATEGORIES:
        expected = S.round_half_up(f0 * out["segments"][0]["scores"][cat] + f1 * out["segments"][1]["scores"][cat])
        assert out["scores"][cat] == expected
    assert out["segments"][0]["moonHouse"] == 4 and out["segments"][1]["moonHouse"] == 5     # Virgo: Sag=4, Cap=5
    assert out["ingresses"][0]["fromHouse"] == 4 and out["ingresses"][0]["toHouse"] == 5


def test_moon_house_difference_changes_the_segment_scores_not_just_the_label():
    out = generate_daily_rashifal(moon_crossing_adapter(), DAY, "libra")    # Moon house 3 (favourable) -> 4
    assert (out["segments"][0]["moonHouse"], out["segments"][1]["moonHouse"]) == (3, 4)
    s0, s1 = out["segments"][0]["scores"], out["segments"][1]["scores"]
    assert s0["love"] > s1["love"] and s0["health"] > s1["health"]          # the Moon drives love and health


def test_astronomy_is_computed_once_per_day_and_shared_by_all_twelve_signs():
    a = FakeAdapter()
    for rashi in ("aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius",
                  "capricorn", "aquarius", "pisces"):
        generate_daily_rashifal(a, DAY, rashi)
    assert a.rise_calls == 2                                  # sunrise and next sunrise, once
    assert day_context(a, DAY, "Asia/Kolkata", LAT, LON) is day_context(a, DAY, "Asia/Kolkata", LAT, LON)


def test_transits_report_the_sunrise_reference_and_the_convention():
    out = generate_transits(FakeAdapter(), DAY)
    assert out["referenceBasis"] == "sunrise"
    assert out["referenceTime"].startswith("2026-12-11T01:00:00")
    assert out["convention"] == "drik-v1"
    assert out["referenceLocation"] == "Ahmedabad, India (fixed default)"
    assert any("fixed Ahmedabad reference location" in w for w in out["warnings"])


def test_weekly_is_monday_to_sunday_mean_of_the_daily_scores_with_half_up_rounding():
    a = moon_crossing_adapter()
    w = generate_weekly_rashifal(a, date(2026, 12, 11), "virgo")          # a Friday
    assert w["weekStart"] == "2026-12-07" and w["weekEnd"] == "2026-12-13" and len(w["daily"]) == 7
    for cat in S.CATEGORIES:
        mean = sum(d["scores"][cat] for d in w["daily"]) / 7
        assert w["scores"][cat] == S.round_half_up(mean)
    assert w["overall"] == S.round_half_up(sum(w["scores"].values()) / 4)
    assert w["reading"]
    # every daily entry equals what the daily endpoint would return for that date
    for d in w["daily"]:
        assert generate_daily_rashifal(a, date.fromisoformat(d["date"]), "virgo")["scores"] == d["scores"]


def test_any_day_of_the_week_gives_the_same_weekly_result():
    a = FakeAdapter()
    mon = generate_weekly_rashifal(a, date(2026, 12, 7), "leo")
    sun = generate_weekly_rashifal(a, date(2026, 12, 13), "leo")
    assert mon["scores"] == sun["scores"] and mon["weekStart"] == sun["weekStart"]


def test_weekly_and_daily_agree_on_the_band_labels_they_use():
    a = FakeAdapter()
    w = generate_weekly_rashifal(a, DAY, "virgo", "en")
    from app.rashifal.engine import NOTES
    assert all(w["scoreNotes"][c] == NOTES["en"][S.band(w["scores"][c])] for c in S.CATEGORIES)


def test_daily_payload_carries_window_flags_and_ruleset_status():
    out = generate_daily_rashifal(FakeAdapter(), DAY, "aquarius")
    assert out["window"]["basis"] == "sunrise" and out["window"]["latitude"] == LAT
    assert out["calculation"]["rulesetStatus"].startswith("unreviewed")
    assert out["calculation"]["aggregation"].startswith("time-weighted")
    assert any("fixed Ahmedabad reference location" in w for w in out["warnings"])
    assert isinstance(out["flags"], list)
