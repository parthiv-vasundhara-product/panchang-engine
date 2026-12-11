import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.timings.timings import compute_timings

SR = datetime(2025, 3, 14, 6, 0, tzinfo=timezone.utc)
SS = SR + timedelta(hours=12)
NSR = SR + timedelta(hours=24)


def by(items, t, **kw):
    return [i for i in items if i["type"] == t and all(i.get(k) == v for k, v in kw.items())]


def test_friday_rahu_is_4th_eighth():
    it = by(compute_timings(4, SR, SS, NSR), "rahu_kaal")[0]
    assert it["startsAt"] == SR + timedelta(hours=4, minutes=30)
    assert it["endsAt"] == SR + timedelta(hours=6)


def test_all_weekday_tables_are_permutations():
    from app.timings.timings import RAHU_SEGMENT, YAMAGANDA_SEGMENT, GULIKA_SEGMENT
    for t in (RAHU_SEGMENT, YAMAGANDA_SEGMENT, GULIKA_SEGMENT):
        assert len(set(t)) == 7 and all(1 <= x <= 8 for x in t)


def test_abhijit_centred_on_midday_and_brahma():
    items = compute_timings(4, SR, SS, NSR)
    a = by(items, "abhijit_muhurta")[0]
    assert (a["startsAt"] + (a["endsAt"] - a["startsAt"]) / 2) == SR + timedelta(hours=6)
    b = by(items, "brahma_muhurta")[0]
    night = (NSR - SS) / 15                       # Drik: 2/15 -> 1/15 of the night before sunrise
    assert b["endsAt"] - b["startsAt"] == night
    assert b["endsAt"] == SR - night


def test_choghadiya_known_sequences():
    items = compute_timings(4, SR, SS, NSR)  # Friday
    day = [i["name"] for i in by(items, "choghadiya", period="day")]
    night = [i["name"] for i in by(items, "choghadiya", period="night")]
    assert day == ["Chal", "Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Chal"]
    assert night == ["Rog", "Kaal", "Labh", "Udveg", "Shubh", "Amrit", "Chal", "Rog"]  # Prokerala, Friday night
    sun = [i["name"] for i in by(compute_timings(6, SR, SS, NSR), "choghadiya", period="day")]
    assert sun[0] == "Udveg"


def test_hora_continuous_cycle():
    items = by(compute_timings(4, SR, SS, NSR), "hora")
    assert len(items) == 24
    assert items[0]["planet"] == "Venus"       # Friday lord
    assert items[1]["planet"] == "Mercury"
    assert items[12]["planet"] == "Mars"       # (Venus idx 1 + 12) % 7 = 6
    # next day's first hora would be idx (1+24)%7 = 4 = Saturn = Saturday lord
    for a, b in zip(items, items[1:]):
        assert a["endsAt"] == b["startsAt"]
    assert items[-1]["endsAt"] == NSR


def test_no_abhijit_on_wednesday():
    assert by(compute_timings(2, SR, SS, NSR), "abhijit_muhurta") == []
    assert len(by(compute_timings(3, SR, SS, NSR), "abhijit_muhurta")) == 1


def test_dur_muhurta_rules():
    # Prokerala: Monday 9th & 12th day muhurtas, Tuesday 4th day + 7th night, Wednesday 8th (noon), Sunday 14th
    def d(wd):
        return by(compute_timings(wd, SR, SS, NSR), "dur_muhurta")
    assert [(i["period"], i["muhurta"]) for i in d(0)] == [("day", 9), ("day", 12)]
    assert [(i["period"], i["muhurta"]) for i in d(1)] == [("day", 4), ("night", 7)]
    assert [(i["period"], i["muhurta"]) for i in d(2)] == [("day", 8)]
    assert [(i["period"], i["muhurta"]) for i in d(6)] == [("day", 14)]
    w = d(2)[0]
    assert w["startsAt"] == SR + timedelta(hours=5, minutes=36)  # 12 h / 15 = 48 min; 7 * 48 = 336 min


def test_varjyam_and_amrit_kaal_windows():
    from datetime import timedelta as td
    from types import SimpleNamespace
    from app.timings.nakshatra_muhurtas import nakshatra_windows
    start = SR
    seg = SimpleNamespace(index=3, name="Rohini", starts_at=start, ends_at=start + td(hours=24))  # Rohini
    out = nakshatra_windows([seg], start - td(hours=1), start + td(days=2))
    v = [i for i in out if i["type"] == "varjyam"][0]
    a = [i for i in out if i["type"] == "amrit_kaal"][0]
    assert v["startsAt"] == start + td(hours=24) * (40 / 60)        # ghati 40
    assert v["endsAt"] - v["startsAt"] == td(hours=24) / 15         # 4 ghatis = 1/15
    assert a["startsAt"] == start + td(hours=24) * (52 / 60)
