"""Lunar month (Masa), Adhika detection, Samvat, Ritu and Ayana.

Rules (Drik / nirayana, rule set "masa-v1"; needs expert approval):

* Amanta lunar month runs new moon -> new moon.
* It is named from the Sun's sidereal rashi (1=Mesha..12=Meena) at the
  new moon that STARTS it:  name index = rashi % 12  (Meena -> Chaitra,
  Mesha -> Vaishakha, ...).
* Adhika: the Sun is in the same rashi at both new moons (no sankranti
  inside the month).  Adhika and the following nija month share a name.
* Kshaya (two sankrantis in one month) is rare; it is flagged, not resolved.
* Purnimanta: Shukla paksha = Amanta month; Krishna paksha = NEXT Amanta month.
* Vikram Samvat: Chaitradi (north) and Kartikadi (Gujarati) both returned.
  Shaka = Chaitradi Vikram - 135.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np

from ..astronomy.ephemeris import AstronomyAdapter
from .angas import _signed_diff

RULE_SET = "masa-v1"
MEAN_ELONGATION_DEG_PER_DAY = 12.1907  # mean Moon-Sun rate
SYNODIC_DAYS = 29.5306

MASA_NAMES = ["Chaitra", "Vaishakha", "Jyeshtha", "Ashadha", "Shravana",
              "Bhadrapada", "Ashwin", "Kartika", "Margashirsha", "Pausha",
              "Magha", "Phalguna"]
RITU_NAMES = ["Vasanta", "Grishma", "Varsha", "Sharad", "Hemanta", "Shishira"]


@dataclass(frozen=True)
class LunarMonth:
    starts_at: datetime       # new moon (UTC)
    ends_at: datetime         # next new moon (UTC)
    name_index: int           # 0=Chaitra .. 11=Phalguna
    is_adhika: bool
    kshaya_possible: bool

    @property
    def name(self) -> str:
        return MASA_NAMES[self.name_index]


def _elongation(adapter, base, offs):
    sun, moon = adapter.sidereal_longitudes(base, offs)
    return (moon - sun) % 360.0


def _new_moon_near(adapter: AstronomyAdapter, guess: datetime,
                   half_window_h: int = 84) -> datetime:
    base = guess.astimezone(timezone.utc)
    offs = np.arange(-half_window_h, half_window_h + 1, 1.0) * 3600.0
    g = _signed_diff(_elongation(adapter, base, offs), 0.0)
    hits = np.nonzero((g[:-1] < 0.0) & (g[1:] >= 0.0) & (np.abs(g[1:]) < 90.0))[0]
    if hits.size != 1:
        raise RuntimeError(f"new moon not uniquely bracketed near {guess}")
    lo, hi = float(offs[hits[0]]), float(offs[hits[0] + 1])
    while hi - lo > 1e-3:
        mid = 0.5 * (lo + hi)
        if float(_signed_diff(_elongation(adapter, base, mid), 0.0)) >= 0.0:
            hi = mid
        else:
            lo = mid
    return base + timedelta(seconds=0.5 * (lo + hi))


def _rashi(adapter, instant: datetime) -> int:
    sun, _ = adapter.sidereal_longitudes(instant, 0.0)
    return int(float(sun) // 30.0) + 1


def lunar_month_at(adapter: AstronomyAdapter, instant: datetime) -> LunarMonth:
    inst = instant.astimezone(timezone.utc)
    d = float(_elongation(adapter, inst, 0.0))
    start = _new_moon_near(adapter, inst - timedelta(days=d / MEAN_ELONGATION_DEG_PER_DAY))
    end = _new_moon_near(adapter, start + timedelta(days=SYNODIC_DAYS))
    r0, r1 = _rashi(adapter, start), _rashi(adapter, end)
    return LunarMonth(
        starts_at=start, ends_at=end,
        name_index=r0 % 12,
        is_adhika=(r0 == r1),
        kshaya_possible=((r1 - r0) % 12 == 2),
    )


def samvat(month: LunarMonth) -> dict:
    """Vikram (Chaitradi + Kartikadi/Gujarati) and Shaka for an Amanta month."""
    y, m, idx = month.starts_at.year, month.starts_at.month, month.name_index
    # Months Pausha..Phalguna that START in Jan-Mar belong to the previous Chaitra-year.
    chaitradi = y + 57 if (idx <= 8 or m >= 11) else y + 56
    kartikadi = chaitradi if idx >= 7 else chaitradi - 1
    return {"vikramChaitradi": chaitradi, "vikramKartikadi": kartikadi,
            "shaka": chaitradi - 135}


def ritu_ayana(adapter: AstronomyAdapter, instant: datetime) -> dict:
    sun, _ = adapter.sidereal_longitudes(instant, 0.0)
    lon = float(sun)
    ritu = RITU_NAMES[int(((lon + 30.0) % 360.0) // 60.0)]  # Meena+Mesha = Vasanta
    uttara = lon >= 270.0 or lon < 90.0
    # Drik/Prokerala "Drik Ritu": 60-degree seasons of the TROPICAL Sun (Vasanta = 330..30).
    trop = float(adapter._tropical_true_lon_deg(adapter._sun, adapter.make_time(instant, 0.0)))
    drik_ritu = RITU_NAMES[int(((trop + 30.0) % 360.0) // 60.0)]
    return {"ritu": ritu, "drikRitu": drik_ritu, "ayana": "Uttarayana" if uttara else "Dakshinayana"}


def masa_info(adapter: AstronomyAdapter, sunrise: datetime, krishna: bool) -> dict:
    cur = lunar_month_at(adapter, sunrise)
    if krishna:
        nxt = lunar_month_at(adapter, cur.ends_at + timedelta(days=1))
        p_name, p_adhika = nxt.name, nxt.is_adhika
    else:
        p_name, p_adhika = cur.name, cur.is_adhika
    return {
        "ruleSet": RULE_SET,
        "amanta": {"name": cur.name, "isAdhika": cur.is_adhika},
        "purnimanta": {"name": p_name, "isAdhika": p_adhika},
        "monthStartsAtUtc": cur.starts_at.isoformat(),
        "monthEndsAtUtc": cur.ends_at.isoformat(),
        "kshayaPossible": cur.kshaya_possible,
        "samvat": samvat(cur),
    }
