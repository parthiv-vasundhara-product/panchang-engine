"""Lunar month (Masa), Adhika detection, Samvat, Ritu and Ayana.

Rules (Drik / nirayana, rule set "masa-v2"; needs expert approval):

* Amanta lunar month runs new moon -> new moon.
* It is named from the Sun's sidereal rashi (1=Mesha..12=Meena) at the
  new moon that STARTS it:  name index = rashi % 12  (Meena -> Chaitra,
  Mesha -> Vaishakha, ...).
* Sankrantis (sidereal solar ingresses) strictly inside the month are found
  explicitly and stored with the decision, for audit.
* Adhika: NO sankranti inside the month.  Adhika and the following nija month share a name.
* Kshaya (two or more sankrantis in one month) is rare; it is flagged and the
  service refuses to publish it (naming rules need expert approval).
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

RULE_SET = "masa-v2"
MEAN_ELONGATION_DEG_PER_DAY = 12.1907  # mean Moon-Sun rate
SYNODIC_DAYS = 29.5306

MASA_NAMES = ["Chaitra", "Vaishakha", "Jyeshtha", "Ashadha", "Shravana",
              "Bhadrapada", "Ashwin", "Kartika", "Margashirsha", "Pausha",
              "Magha", "Phalguna"]
RASHI_NAMES = ["Mesha", "Vrishabha", "Mithuna", "Karka", "Simha", "Kanya",
               "Tula", "Vrishchika", "Dhanu", "Makara", "Kumbha", "Meena"]
RITU_NAMES = ["Vasanta", "Grishma", "Varsha", "Sharad", "Hemanta", "Shishira"]


@dataclass(frozen=True)
class LunarMonth:
    starts_at: datetime       # new moon (UTC)
    ends_at: datetime         # next new moon (UTC)
    name_index: int           # 0=Chaitra .. 11=Phalguna
    is_adhika: bool
    kshaya_possible: bool
    sankrantis: tuple = ()    # ({"rashi": 1..12, "name": ..., "atUtc": iso}, ...) strictly inside the month
    decision: str = ""        # why it is nija / adhika / kshaya-possible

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


def sankrantis_between(adapter: AstronomyAdapter, start: datetime, end: datetime,
                       step_s: float = 6 * 3600.0) -> list[dict]:
    """Sidereal solar ingresses (Sun reaching a multiple of 30 deg) strictly inside (start, end).

    The Sun moves < 1.02 deg/day, so a 6 h grid cannot skip an ingress; each is then bisected to 1 ms."""
    base = start.astimezone(timezone.utc)
    span = (end - start).total_seconds()
    offs = np.append(np.arange(0.0, span, step_s), span)
    sun, _ = adapter.sidereal_longitudes(base, offs)
    idx = np.floor(np.asarray(sun) / 30.0).astype(int) % 12
    out = []
    for i in np.nonzero(idx[1:] != idx[:-1])[0]:
        new = int(idx[i + 1])
        target = (new * 30.0) % 360.0
        lo, hi = float(offs[i]), float(offs[i + 1])
        while hi - lo > 1e-3:
            mid = 0.5 * (lo + hi)
            sm, _ = adapter.sidereal_longitudes(base, mid)
            if float(_signed_diff(float(sm), target)) >= 0.0:
                hi = mid
            else:
                lo = mid
        at = base + timedelta(seconds=0.5 * (lo + hi))
        if start < at < end:
            out.append({"rashi": new + 1, "name": RASHI_NAMES[new], "atUtc": at.isoformat()})
    return out


def lunar_month_at(adapter: AstronomyAdapter, instant: datetime) -> LunarMonth:
    inst = instant.astimezone(timezone.utc)
    d = float(_elongation(adapter, inst, 0.0))
    start = _new_moon_near(adapter, inst - timedelta(days=d / MEAN_ELONGATION_DEG_PER_DAY))
    end = _new_moon_near(adapter, start + timedelta(days=SYNODIC_DAYS))
    r0 = _rashi(adapter, start)
    sank = sankrantis_between(adapter, start, end)
    n = len(sank)
    decision = ("NO_SANKRANTI_ADHIKA" if n == 0 else "ONE_SANKRANTI_NIJA" if n == 1
                else "MULTIPLE_SANKRANTIS_KSHAYA_POSSIBLE")
    return LunarMonth(
        starts_at=start, ends_at=end,
        name_index=r0 % 12,
        is_adhika=(n == 0),
        kshaya_possible=(n >= 2),
        sankrantis=tuple(sank), decision=decision,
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
    # Basis of every field is stated so tropical and sidereal values are never mistaken for each other.
    # Boundaries are lower-inclusive: a season/ayana starts at exactly its boundary longitude.
    return {"ritu": ritu, "drikRitu": drik_ritu, "ayana": "Uttarayana" if uttara else "Dakshinayana",
            "rituBasis": "sidereal-sun", "drikRituBasis": "tropical-sun", "ayanaBasis": "sidereal-sun"}


def masa_info(adapter: AstronomyAdapter, sunrise: datetime, krishna: bool) -> dict:
    cur = lunar_month_at(adapter, sunrise)
    if krishna and not cur.is_adhika:
        # In a regular month, Purnimanta Krishna Paksha belongs to the next
        # Amanta month. An Adhika month is the exception: its Krishna Paksha
        # retains the Adhika label instead of switching early to the following
        # Nija month with the same name (e.g. Jyeshtha Adhika, June 2026).
        # The Krishna Paksha *before* an Adhika month takes the upcoming
        # month's name but is still the Nija month: Drik shows "Jyeshtha"
        # (no Adhik) on 2026-05-16 and "Shravana" on 2023-07-15..17, so the
        # next month's Adhika flag must not be inherited here.
        nxt = lunar_month_at(adapter, cur.ends_at + timedelta(days=1))
        p_name, p_adhika = nxt.name, False
    else:
        p_name, p_adhika = cur.name, cur.is_adhika
    return {
        "ruleSet": RULE_SET,
        "amanta": {"name": cur.name, "isAdhika": cur.is_adhika},
        "purnimanta": {"name": p_name, "isAdhika": p_adhika},
        "monthStartsAtUtc": cur.starts_at.isoformat(),
        "monthEndsAtUtc": cur.ends_at.isoformat(),
        "kshayaPossible": cur.kshaya_possible,
        "sankrantis": list(cur.sankrantis),
        "decision": cur.decision,
        "samvat": samvat(cur),
    }
