"""Reproducible audit: engine (drik-v1) vs Drik sidereal positions at identical timestamps.

Inputs (both read from Drik, `&time=HH:MM:SS` URL parameter, geoname-id per city):
  validation/reference/drik_positions_multi.txt      29 Ahmedabad observations, label time = clock time (16:36-16:38 IST)
  validation/reference/drik_positions_multiloc.txt   44 observations, 6 cities, explicit local times
Run:  .venv/Scripts/python.exe validation/audit_positions_vs_drik.py
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.astronomy.ephemeris import AstronomyAdapter  # noqa: E402
from app.domain.angas import NAKSHATRA_NAMES  # noqa: E402

G = ["sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu"]
a = AstronomyAdapter()


def load_multi():
    out = []
    for line in (ROOT / "validation/reference/drik_positions_multi.txt").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        p = line.split()
        d, m, y = map(int, p[0].split("/"))
        t = datetime(y, m, d, 16, int(p[1][:2]), int(p[1][2:]), tzinfo=ZoneInfo("Asia/Kolkata"))
        ref = {g: (int("".join(c for c in v if c.isdigit())), v[-1] == "R" or "R" in v, "C" in v, None, None)
               for g, v in zip(G, p[2:])}
        out.append(("ahm-clock", "Asia/Kolkata", t, ref))
    return out


def load_multiloc():
    plan = json.loads((ROOT / "validation/reference/_obs_plan.json").read_text())
    rows = {int(l.split()[0]): l.split()[1:] for l in (ROOT / "validation/reference/_multiloc_rows.txt").read_text().splitlines() if l}
    out = []
    for k, (name, city, gid, d, tm, tz) in enumerate(plan):
        dd, mm, yy = map(int, d.split("/"))
        h, mi, s = map(int, tm.split(":"))
        # 25/10/2026 01:30 in London happens twice (BST->GMT); Drik used the second (GMT) occurrence -> fold=1
        t = datetime(yy, mm, dd, h, mi, s, tzinfo=ZoneInfo(tz), fold=1 if (tz == "Europe/London" and d == "25/10/2026") else 0)
        ref = {}
        for g, tok in zip(G, rows[k]):
            digits = "".join(itertools_takewhile_digit(tok))
            rest = tok[len(digits):]
            ref[g] = (int(digits), rest[0] == "R", "C" in rest[:2], rest[rest.index("F") if "F" in rest else rest.index("R"):][1:].lstrip("C")[:-1], int(rest[-1]))
        out.append((f"{name}/{city}", tz, t, ref))
    return out


def itertools_takewhile_digit(s):
    for c in s:
        if c.isdigit():
            yield c
        else:
            return


def dd(engine_deg, ref_as):
    return ((engine_deg * 3600 - ref_as + 648000) % 1296000) - 648000


def analyse(rows, label):
    res = {g: [] for g in G}
    spd = {g: [] for g in G}
    retro_mis, sign_mis, pada_mis = [], [], []
    for name, tz, t, ref in rows:
        p = a.sidereal_planetary_positions(t)["positions"]
        for g in G:
            r = ref[g][0]
            e = p[g]["longitude"]
            res[g].append(dd(e, r))
            spd[g].append(p[g]["speed"] / 24.0)
            if int(e // 30) != int(r / 3600 // 30):
                sign_mis.append((name, t.isoformat(), g, round(e, 5), r / 3600))
            if g not in ("rahu", "ketu") and p[g]["retrograde"] != ref[g][1]:
                retro_mis.append((name, t.isoformat(), g, round(p[g]["speed"], 4), "drik retro" if ref[g][1] else "drik direct"))
            if ref[g][4] is not None:
                pd = int(e * 108 / 360) % 4 + 1
                if pd != ref[g][4]:
                    pada_mis.append((name, g, round(e, 5), pd, ref[g][4]))
    print(f"\n== {label}: {len(rows)} observations ==")
    for g in G:
        x = np.array(res[g])
        print(f"{g:8s} at label time: mean {x.mean():7.2f}  max|d| {abs(x).max():6.2f}  rms {np.sqrt((x**2).mean()):6.2f} arcsec")
    nm = [g for g in G if g not in ("moon",)]
    R = np.concatenate([res[g] for g in nm]); S = np.concatenate([spd[g] for g in nm])
    A = np.column_stack([S, np.ones_like(S)])
    sol = np.linalg.lstsq(A, -R, rcond=None)[0]
    rr = R + A @ sol
    cov = (rr ** 2).sum() / (len(R) - 2) * np.linalg.inv(A.T @ A)
    print(f"joint non-Moon fit: shift {sol[0]:.1f} +/- {np.sqrt(cov[0,0]):.1f} s, constant {sol[1]:.2f} +/- {np.sqrt(cov[1,1]):.2f} arcsec, rms {np.sqrt((rr**2).mean()):.2f}")
    for sh in (0, 60, 65, 69.1):
        x = R + S * sh
        print(f"  non-Moon rms with shift {sh:5.1f} s: {np.sqrt((x**2).mean()):.2f} arcsec")
    print("sign mismatches:", sign_mis)
    print("retrograde mismatches:", retro_mis)
    print("pada mismatches:", pada_mis)
    # Moon: the drik-v1 convention applies a -20 arcsec Moon offset tuned on Panchang end times
    X = np.array(res["moon"]); SM = np.array(spd["moon"])
    AM = np.column_stack([SM, np.ones_like(SM)]); sm = np.linalg.lstsq(AM, -X, rcond=None)[0]
    print(f"Moon joint fit: shift {sm[0]:.1f} s, constant {sm[1]:.1f} arcsec; residual rms {np.sqrt(((X + AM @ sm)**2).mean()):.2f}")
    # the drik-v1 Moon offset moves the Moon +20 arcsec; undo it to see the mean-Lahiri Moon
    Xm = X - 20.0
    print(f"Moon at label time: mean {X.mean():.1f} arcsec (rms {np.sqrt((X**2).mean()):.1f}); with the Panchang Moon offset undone: "
          f"mean {Xm.mean():.1f}; undone and +60 s / +65 s / +69.1 s: rms "
          + " / ".join(f"{np.sqrt(((Xm + SM * sh)**2).mean()):.1f}" for sh in (60, 65, 69.1)))
    cities = {}
    for (name, tz, t, ref), i in zip(rows, range(len(rows))):
        cities.setdefault(tz, []).append(i)
    for tz, idx in cities.items():
        Rr = np.concatenate([[res[g][i] for i in idx] for g in nm]); Ss = np.concatenate([[spd[g][i] for i in idx] for g in nm])
        Aa = np.column_stack([Ss, np.ones_like(Ss)]); so = np.linalg.lstsq(Aa, -Rr, rcond=None)[0]
        print(f"  {tz:20s} n={len(idx):2d} shift {so[0]:6.1f} s  const {so[1]:5.2f}")


if __name__ == "__main__":
    analyse(load_multi(), "Ahmedabad, clock-time labels")
    analyse(load_multiloc(), "6 cities, explicit times")
