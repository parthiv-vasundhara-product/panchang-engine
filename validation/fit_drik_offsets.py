"""Re-derive the drik-v1 compatibility offsets from the Drik reference samples, with a calibration/holdout split.

  .venv\\Scripts\\python validation\\fit_drik_offsets.py            (prints; writes validation/reports/drik_fit.md)

Model (arcseconds, applied exactly as in app/astronomy/ephemeris.py):
    ayan' = mean Lahiri + A         sidereal Sun  = true - ayan'
                                    sidereal Moon = true - ayan' - M
so a boundary quantity shifts by   tithi/karana (Moon-Sun): -M     nakshatra (Moon): -(A+M)
                                   yoga (Sun+Moon): -(2A+M).
Baseline = astronomical convention WITHOUT nutation and with zero offsets.  For each Drik end time the signed
time residual r = engine - Drik (Drik shows whole minutes, truncated, so +30 s is the expected centre) is turned
into the angle shift d = omega * r that would remove it, and (A, M) is the least-squares solution of those
equations on the CALIBRATION samples only.  The HOLDOUT samples are never used for fitting.
Split: samples sorted by (date, city); every 2nd one (index 1, 3, ...) is holdout.
"""
import json
import re
import statistics
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from app.astronomy.ephemeris import CONVENTIONS, AstronomyAdapter
from app.domain.daily_panchang import compute_daily
from cities import CITIES

IST = ZoneInfo("Asia/Kolkata")
CITY = {c.id: c for c in CITIES}
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
COEF = {"tithi": (0.0, -1.0), "karana": (0.0, -1.0), "nakshatra": (-1.0, -1.0), "yoga": (-2.0, -1.0)}  # (A, M)
EXPECTED_CENTRE_S = 30.0     # truncated-minute display


def parse_time(s, d):
    m = re.match(r"(\d{1,2}):(\d{2}) (AM|PM)(?:, (\w{3}) (\d{1,2}))?$", (s or "").strip())
    if not m:
        return None
    h = int(m[1]) % 12 + (12 if m[3] == "PM" else 0)
    dd = d
    if m[4]:
        dd = date(d.year, MONTHS[m[4]], int(m[5]))
        if dd < d:
            dd = date(d.year + 1, MONTHS[m[4]], int(m[5]))
    return datetime(dd.year, dd.month, dd.day, h, int(m[2]), tzinfo=IST)


def make_adapter(a_arcsec, m_arcsec, nutation=False):
    ad = AstronomyAdapter(convention="astronomical")
    ad._conv = {**CONVENTIONS["astronomical"], "nutation": nutation, "ayan_arcsec": a_arcsec, "moon_arcsec": m_arcsec,
                "moon_window": "sunrise_to_sunrise", "moon_horizon": (0.0, 0.0)}
    return ad


def samples():
    data = json.loads((ROOT / "validation/reference/drik_panchang_samples.json").read_text(encoding="utf-8"))
    s = sorted(data["samples"], key=lambda x: (x["date"], x["city"]))
    return [(x, "holdout" if i % 2 else "calibration") for i, x in enumerate(s)]


def residuals(adapter):
    """[(set, city, date, kind, residual_s, omega_deg_per_s)] for every Drik end time."""
    out = []
    for s, part in samples():
        d = date.fromisoformat(s["date"])
        r = compute_daily(adapter, CITY[s["city"]], d)
        for kind in COEF:
            name, upto = s[kind]
            ref = parse_time(upto, d)
            if ref is None:
                continue
            end = datetime.fromisoformat(r[kind]["atSunrise"]["endsAtUtc"])
            resid = (end - ref).total_seconds()
            sun, moon = (np.asarray(v, float) for v in adapter.sidereal_longitudes(end, np.array([-1800.0, 1800.0])))
            q = {"tithi": moon - sun, "karana": moon - sun, "nakshatra": moon, "yoga": sun + moon}[kind]
            omega = ((q[1] - q[0] + 180.0) % 360.0 - 180.0) / 3600.0
            out.append((part, s["city"], s["date"], kind, resid, omega))
    return out


def fit(rows):
    """Least squares for (A, M) in arcsec from calibration rows."""
    X, y = [], []
    for part, _, _, kind, resid, omega in rows:
        if part != "calibration":
            continue
        a, m = COEF[kind]
        X.append([a, m]); y.append(omega * 3600.0 * (resid - EXPECTED_CENTRE_S))   # arcsec shift needed
    sol, *_ = np.linalg.lstsq(np.array(X), np.array(y), rcond=None)
    return float(sol[0]), float(sol[1])


def stats(rows, part):
    v = [r[4] for r in rows if r[0] == part]
    return (f"n={len(v):2d} median={statistics.median(v):+6.1f}s mean={statistics.mean(v):+6.1f}s "
            f"min={min(v):+5.0f}s max={max(v):+5.0f}s") if v else "n=0"


def main():
    base = residuals(make_adapter(0.0, 0.0))
    A, M = fit(base)
    fitted = residuals(make_adapter(A, M))
    shipped = residuals(AstronomyAdapter())     # drik-v1 as shipped
    cur = CONVENTIONS["drik-v1"]
    lines = ["# drik-v1 offset fit (calibration/holdout)", "",
             f"Calibration fit (arcsec): ayanamsha offset A = {A:+.1f}, Moon offset M = {M:+.1f}",
             f"Shipped drik-v1: A = {cur['ayan_arcsec']:+.1f}, M = {cur['moon_arcsec']:+.1f}", "",
             "Residual = engine - Drik end time (Drik displays truncated minutes: expected centre ~ +30 s).", ""]
    for title, rows in (("baseline (no offsets, no nutation)", base), ("fitted on calibration only", fitted),
                        ("shipped drik-v1", shipped)):
        lines += [f"## {title}", "```", f"calibration  {stats(rows, 'calibration')}", f"holdout      {stats(rows, 'holdout')}", "```"]
    lines += ["", "## Per-event residuals, shipped drik-v1", "```"]
    lines += [f"{p:11s} {c:10s} {d} {k:10s} {r:+6.0f}s" for p, c, d, k, r, _ in shipped]
    lines.append("```")
    text = "\n".join(lines)
    print(text)
    (ROOT / "validation/reports/drik_fit.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
