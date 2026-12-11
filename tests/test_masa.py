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
