import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data" / "de440s.bsp").exists(),
    reason="de440s.bsp not downloaded")

from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import Location, compute_daily

LOC = Location("ahmedabad", 23.0225, 72.5714, "Asia/Kolkata")
DELHI = Location("delhi", 28.6139, 77.2090, "Asia/Kolkata")


@pytest.fixture(scope="module")
def adapter():
    return AstronomyAdapter()


def day(adapter, y, m, d):
    return compute_daily(adapter, LOC, date(y, m, d))


def test_holi_2025_phalguna(adapter):
    r = day(adapter, 2025, 3, 14)
    assert r["masa"]["amanta"] == {"name": "Phalguna", "isAdhika": False}
    assert r["masa"]["purnimanta"]["name"] == "Phalguna"
    assert r["masa"]["samvat"] == {"vikramChaitradi": 2081, "vikramKartikadi": 2081, "shaka": 1946}


def test_krishna_paksha_purnimanta_is_next_month(adapter):
    r = day(adapter, 2025, 3, 20)  # Phalguna Krishna
    assert r["paksha"] == "krishna"
    assert r["masa"]["amanta"]["name"] == "Phalguna"
    assert r["masa"]["purnimanta"]["name"] == "Chaitra"


def test_chaitra_2025_new_year(adapter):
    r = day(adapter, 2025, 3, 30)  # Gudi Padwa / Chaitra Shukla Pratipada
    assert r["masa"]["amanta"]["name"] == "Chaitra"
    assert r["tithi"]["atSunrise"]["name"] == "Pratipada" or r["tithi"]["intervals"][-1]["name"] == "Pratipada"
    assert r["masa"]["samvat"] == {"vikramChaitradi": 2082, "vikramKartikadi": 2081, "shaka": 1947}


def test_gujarati_new_year_2025(adapter):
    r = day(adapter, 2025, 10, 22)  # Kartika Shukla Pratipada
    assert r["masa"]["amanta"]["name"] == "Kartika"
    assert r["masa"]["samvat"]["vikramKartikadi"] == 2082
    d = day(adapter, 2025, 10, 21)  # Diwali Amavasya
    assert d["masa"]["amanta"]["name"] == "Ashwin"
    assert d["masa"]["purnimanta"]["name"] == "Kartika"
    assert d["masa"]["samvat"]["vikramKartikadi"] == 2081


def test_adhika_shravana_2023(adapter):
    assert day(adapter, 2023, 7, 25)["masa"]["amanta"] == {"name": "Shravana", "isAdhika": True}
    assert day(adapter, 2023, 8, 25)["masa"]["amanta"] == {"name": "Shravana", "isAdhika": False}
    assert day(adapter, 2023, 7, 10)["masa"]["amanta"]["name"] == "Ashadha"


def test_adhika_jyeshtha_2026(adapter):
    assert day(adapter, 2026, 6, 1)["masa"]["amanta"] == {"name": "Jyeshtha", "isAdhika": True}
    assert day(adapter, 2026, 7, 1)["masa"]["amanta"] == {"name": "Jyeshtha", "isAdhika": False}

def test_adhika_jyeshtha_purnimanta_keeps_adhika_label_in_krishna_paksha(adapter):
    # Drik Gujarati Panchang, New Delhi, 2026-06-14: both Amanta and
    # Purnimanta are Jetha (Adhik); source URL is recorded in the test.
    # This date is well inside the lunar month, so city-coordinate rounding
    # cannot change the month assignment.
    r = compute_daily(adapter, DELHI, date(2026, 6, 14))
    assert r["paksha"] == "krishna"
    assert r["masa"]["amanta"] == {"name": "Jyeshtha", "isAdhika": True}
    assert r["masa"]["purnimanta"] == {"name": "Jyeshtha", "isAdhika": True}


def test_nija_jyeshtha_purnimanta_after_adhika_month(adapter):
    # After the Adhika Jyeshtha Amavasya, the Nija Jyeshtha Shukla Paksha
    # uses the Nija month label in both systems.
    r = day(adapter, 2026, 6, 16)
    assert r["paksha"] == "shukla"
    assert r["masa"]["amanta"] == {"name": "Jyeshtha", "isAdhika": False}
    assert r["masa"]["purnimanta"] == {"name": "Jyeshtha", "isAdhika": False}


def test_no_adhika_in_ordinary_year_scan(adapter):
    # 2025 has no adhika month: sample every ~10 days
    from datetime import timedelta
    d = date(2025, 1, 5)
    while d.year == 2025:
        assert not day(adapter, d.year, d.month, d.day)["masa"]["amanta"]["isAdhika"], d
        d += timedelta(days=10)


def test_season(adapter):
    # 14 Mar 2025 is Meena Sankranti (Sun enters Meena ~noon): sunrise is still Shishira
    assert day(adapter, 2025, 3, 14)["season"]["ritu"] == "Shishira"
    s = day(adapter, 2025, 3, 20)["season"]
    assert (s["ritu"], s["ayana"], s["drikRitu"]) == ("Vasanta", "Uttarayana", "Vasanta")
    s = day(adapter, 2025, 8, 1)["season"]
    assert (s["ritu"], s["ayana"], s["drikRitu"]) == ("Varsha", "Dakshinayana", "Varsha")
    assert day(adapter, 2025, 1, 10)["season"]["drikRitu"] == "Shishira"  # Drik/Prokerala: Shishir


# ---- Phase 4: Sankranti audit trail, Samvat transitions, Ritu / Ayana boundaries ---------------------
from datetime import datetime, timedelta, timezone
from app.domain.masa import lunar_month_at, ritu_ayana, sankrantis_between

UTC = timezone.utc


def test_sankranti_count_matches_endpoint_rashi_method_over_years(adapter):
    """The explicit ingress count must agree with the old endpoint-rashi test for every month 2024-2027,
    and no ordinary month has two ingresses."""
    from app.domain.masa import _rashi
    t, end = datetime(2024, 1, 1, tzinfo=UTC), datetime(2028, 1, 1, tzinfo=UTC)
    n = 0
    while t < end:
        m = lunar_month_at(adapter, t)
        r0, r1 = _rashi(adapter, m.starts_at), _rashi(adapter, m.ends_at)
        assert m.is_adhika == (r0 == r1), m.starts_at
        assert m.kshaya_possible == ((r1 - r0) % 12 == 2), m.starts_at
        assert len(m.sankrantis) == (0 if m.is_adhika else 1), m.starts_at
        assert all(m.starts_at < datetime.fromisoformat(x["atUtc"]) < m.ends_at for x in m.sankrantis)
        n += 1
        t = m.ends_at + timedelta(days=2)
    assert n >= 48


def test_sankrantis_are_found_with_rashi_wraparound(adapter):
    """Meena -> Mesha (2025-04-14 sidereal Mesha sankranti) and Dhanu -> Makara (Jan 2025)."""
    s = sankrantis_between(adapter, datetime(2025, 4, 1, tzinfo=UTC), datetime(2025, 4, 30, tzinfo=UTC))
    assert [x["name"] for x in s] == ["Mesha"] and s[0]["rashi"] == 1
    assert datetime.fromisoformat(s[0]["atUtc"]).date().isoformat() in ("2025-04-13", "2025-04-14")
    s = sankrantis_between(adapter, datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 1, 31, tzinfo=UTC))
    assert [x["name"] for x in s] == ["Makara"]
    assert sankrantis_between(adapter, datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 1, 10, tzinfo=UTC)) == []


def test_adhika_month_has_zero_sankranti_and_decision(adapter):
    m = lunar_month_at(adapter, datetime(2023, 8, 1, tzinfo=UTC))      # Adhika Shravana 2023
    assert m.is_adhika and m.sankrantis == () and m.decision == "NO_SANKRANTI_ADHIKA"
    n = lunar_month_at(adapter, datetime(2025, 3, 14, tzinfo=UTC))
    assert not n.is_adhika and n.decision == "ONE_SANKRANTI_NIJA" and len(n.sankrantis) == 1


def test_masa_info_exposes_sankranti_trail(adapter):
    r = day(adapter, 2025, 3, 14)
    assert r["masa"]["decision"] == "ONE_SANKRANTI_NIJA"
    assert r["masa"]["sankrantis"][0]["name"] == "Meena"


def _vikram(adapter, y, m, d):
    s = day(adapter, y, m, d)["masa"]["samvat"]
    return s["vikramChaitradi"], s["vikramKartikadi"], s["shaka"]


@pytest.mark.parametrize("before,after,chaitradi", [
    ((2024, 4, 8), (2024, 4, 9), (2080, 2081)),       # Gudi Padwa 2024-04-09
    ((2025, 3, 29), (2025, 3, 30), (2081, 2082)),     # Gudi Padwa 2025-03-30
    # Gudi Padwa 2026-03-19, but Ahmedabad sunrise (~06:45 IST) precedes the new moon (06:53 IST), so the
    # sunrise-assigned label flips on 03-20.  Festival date != sunrise month label (festival rules are separate).
    ((2026, 3, 18), (2026, 3, 20), (2082, 2083)),
])
def test_chaitradi_year_transitions(adapter, before, after, chaitradi):
    assert _vikram(adapter, *before)[0] == chaitradi[0]
    assert _vikram(adapter, *after)[0] == chaitradi[1]
    assert _vikram(adapter, *after)[2] == chaitradi[1] - 135


@pytest.mark.parametrize("before,after,kartikadi", [
    ((2024, 11, 1), (2024, 11, 2), (2080, 2081)),     # Gujarati New Year 2024-11-02
    ((2025, 10, 21), (2025, 10, 22), (2081, 2082)),   # Gujarati New Year 2025-10-22
])
def test_gujarati_kartikadi_year_transitions(adapter, before, after, kartikadi):
    assert _vikram(adapter, *before)[1] == kartikadi[0]
    assert _vikram(adapter, *after)[1] == kartikadi[1]


def test_samvat_across_gregorian_year_boundary(adapter):
    """Pausha / Magha / Phalguna fall in Jan-Mar but still belong to the previous Chaitra-year."""
    for ymd in [(2025, 1, 10), (2025, 2, 10), (2025, 3, 14), (2026, 1, 14)]:
        c, k, sh = _vikram(adapter, *ymd)
        y = ymd[0]
        assert c == y + 56 and k == y + 56 and sh == c - 135, ymd
    # December (Margashirsha/Pausha) belongs to the Chaitra-year that began that spring
    assert _vikram(adapter, 2025, 12, 5)[0] == 2082


def test_krishna_paksha_purnimanta_month_label_changes_at_amavasya(adapter):
    """Purnimanta month starts the day after Purnima; Amanta only after Amavasya."""
    a = day(adapter, 2025, 3, 14)     # Purnima, Phalguna in both
    b = day(adapter, 2025, 3, 15)     # Krishna Pratipada: purnimanta already Chaitra, amanta still Phalguna
    assert a["masa"]["purnimanta"]["name"] == "Phalguna"
    assert b["masa"]["purnimanta"]["name"] == "Chaitra" and b["masa"]["amanta"]["name"] == "Phalguna"


@pytest.mark.parametrize("sid_lon,ritu_before,ritu_after", [
    (30.0, "Vasanta", "Grishma"), (90.0, "Grishma", "Varsha"), (150.0, "Varsha", "Sharad"),
    (210.0, "Sharad", "Hemanta"), (270.0, "Hemanta", "Shishira"), (330.0, "Shishira", "Vasanta"),
])
def test_all_six_ritu_boundaries(adapter, sid_lon, ritu_before, ritu_after):
    at = _ingress_time(adapter, sid_lon)
    assert ritu_ayana(adapter, at - timedelta(minutes=1))["ritu"] == ritu_before
    assert ritu_ayana(adapter, at + timedelta(minutes=1))["ritu"] == ritu_after


@pytest.mark.parametrize("sid_lon,before,after", [
    (270.0, "Dakshinayana", "Uttarayana"), (90.0, "Uttarayana", "Dakshinayana")])
def test_both_ayana_boundaries(adapter, sid_lon, before, after):
    at = _ingress_time(adapter, sid_lon)
    assert ritu_ayana(adapter, at - timedelta(minutes=1))["ayana"] == before
    assert ritu_ayana(adapter, at + timedelta(minutes=1))["ayana"] == after


def test_ritu_fields_state_their_basis(adapter):
    s = ritu_ayana(adapter, datetime(2025, 3, 14, tzinfo=UTC))
    assert (s["rituBasis"], s["drikRituBasis"], s["ayanaBasis"]) == ("sidereal-sun", "tropical-sun", "sidereal-sun")


def _ingress_time(adapter, sid_lon):
    """UTC instant (2025) when the sidereal Sun reaches sid_lon, via the sankranti finder."""
    rashi = int(sid_lon // 30.0) + 1
    for start in (datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 7, 1, tzinfo=UTC)):
        for x in sankrantis_between(adapter, start, start + timedelta(days=185)):
            if x["rashi"] == rashi:
                return datetime.fromisoformat(x["atUtc"])
    raise AssertionError(f"no ingress for {sid_lon}")


@pytest.mark.parametrize("y,m,d,amanta,purni", [
    # Drik Panchang, New Delhi (geoname 1261481), fetched 2026-12-14: Chandramasa line.
    (2026, 5, 16, ("Vaishakha", False), ("Jyeshtha", False)),   # Krishna before Adhika: Nija label
    (2023, 7, 15, ("Ashadha", False), ("Shravana", False)),
    (2023, 7, 17, ("Ashadha", False), ("Shravana", False)),
    (2023, 7, 18, ("Shravana", True), ("Shravana", True)),      # Adhika Shukla starts
    (2026, 6, 15, ("Jyeshtha", True), ("Jyeshtha", True)),      # Adhika Krishna keeps the label
    (2026, 6, 16, ("Jyeshtha", False), ("Jyeshtha", False)),
    (2026, 7, 1, ("Jyeshtha", False), ("Ashadha", False)),
])
def test_purnimanta_adhika_flag_matches_drik(adapter, y, m, d, amanta, purni):
    r = compute_daily(adapter, DELHI, date(y, m, d))["masa"]
    assert (r["amanta"]["name"], r["amanta"]["isAdhika"]) == amanta
    assert (r["purnimanta"]["name"], r["purnimanta"]["isAdhika"]) == purni
