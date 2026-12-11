"""Re-fit the drik-v1 ayanamsha (A) and Moon (M) offsets using interval constraints, with a holdout.

  .venv\\Scripts\\python validation\\fit_anga_intervals.py     (prints; writes validation/reports/anga_interval_fit.md)

Drik shows whole minutes and (we assume) truncates, so for every anga end time the shown value S and Drik's
true value D satisfy S <= D < S + 60 s.  If the engine reproduced Drik exactly, the residual
r = engine - shown would lie in [0, 60).  A least-squares fit toward the centre (+30 s) treats every sample
as if it had the same truncation error; the interval method instead asks which (A, M) puts as many residuals
as possible inside [0, 60) and, among those, maximises the smallest margin to either edge.

Model (same as fit_drik_offsets.py): r(A, M) = r0 - (a*A + m*M) / omega, with (a, m) = (0,-1) tithi/karana,
(-1,-1) nakshatra, (-2,-1) yoga and omega the angle rate in arcsec/s, r0 measured with zero offsets and no nutation.

Data: validation/reference/drik_panchang_samples.json (11 city-days) + drik_anga_samples_2.json (21 dates).
Split: all events sorted by (date, kind); every 2nd DATE (not event) is holdout, so no date is in both halves.
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from app.astronomy.ephemeris import CONVENTIONS  # noqa: E402
from app.domain.daily_panchang import compute_daily  # noqa: E402
from cities import CITIES  # noqa: E402
from fit_drik_offsets import COEF, make_adapter, parse_time  # noqa: E402

CITY = {c.id: c for c in CITIES}
SHIPPED = (CONVENTIONS["drik-v1"]["ayan_arcsec"], CONVENTIONS["drik-v1"]["moon_arcsec"])


def load():
    out = []
    for f in ("drik_panchang_samples.json", "drik_anga_samples_2.json"):
        out += json.loads((ROOT / "validation/reference" / f).read_text(encoding="utf-8"))["samples"]
    return sorted(out, key=lambda s: (s["date"], s["city"]))


def events(adapter):
    """[(date, city, kind, r0_seconds, omega_arcsec_per_s)] with zero offsets."""
    ev, cache = [], {}
    for s in load():
        d = date.fromisoformat(s["date"])
        key = (s["city"], s["date"])
        if key not in cache:
            cache[key] = compute_daily(adapter, CITY[s["city"]], d)
        r = cache[key]
        for kind in COEF:
            name, upto = s[kind]
            ref = parse_time(upto, d)
            if ref is None:
                continue
            seg = r[kind]["atSunrise"]
            if seg["name"] != name:
                print(f"skip (name differs) {s['city']} {s['date']} {kind}: engine {seg['name']} / Drik {name}")
                continue
            end = datetime.fromisoformat(seg["endsAtUtc"])
            sun, moon = (np.asarray(v, float) for v in adapter.sidereal_longitudes(end, np.array([-1800.0, 1800.0])))
            q = {"tithi": moon - sun, "karana": moon - sun, "nakshatra": moon, "yoga": sun + moon}[kind]
            omega = ((q[1] - q[0] + 180.0) % 360.0 - 180.0) / 3600.0 * 3600.0     # arcsec per second
            ev.append((s["date"], s["city"], kind, (end - ref).total_seconds(), omega))
    return ev


def residuals(ev, A, M):
    return np.array([r0 - (COEF[k][0] * A + COEF[k][1] * M) / om for _, _, k, r0, om in ev])


def margin(r):
    return float(np.min(np.minimum(r, 60.0 - r)))


def violations(r):
    return int(np.sum((r < 0) | (r >= 60)))


def search(ev):
    best = None
    for A in np.arange(-10.0, 60.0, 0.25):
        for M in np.arange(-60.0, 20.0, 0.25):
            r = residuals(ev, A, M)
            sc = (-violations(r), margin(r))
            if best is None or sc > best[0]:
                best = (sc, A, M)
    return best[1], best[2]


def summary(ev, A, M, label):
    r = residuals(ev, A, M)
    lines = [f"{label:34s} A={A:+6.2f} M={M:+6.2f}  n={len(r)} outside[0,60)={violations(r)} "
             f"min={r.min():+5.0f} max={r.max():+5.0f} mean={r.mean():+5.1f}"]
    for k in COEF:
        v = np.array([x for x, e in zip(r, ev) if e[2] == k])
        lines.append(f"    {k:9s} n={len(v):2d} min={v.min():+5.0f} max={v.max():+5.0f} mean={v.mean():+5.1f}")
    return lines


def main():
    ev = events(make_adapter(0.0, 0.0))
    dates = sorted({e[0] for e in ev})
    hold = {d for i, d in enumerate(dates) if i % 2}
    cal = [e for e in ev if e[0] not in hold]
    ho = [e for e in ev if e[0] in hold]
    Ac, Mc = search(cal)
    Aa, Ma = search(ev)
    out = ["# Anga end-time interval fit (drik-v1 offsets)", "",
           f"events={len(ev)} dates={len(dates)}  calibration={len(cal)}  holdout={len(ho)}", "",
           f"shipped drik-v1: A={SHIPPED[0]:+.1f}  M={SHIPPED[1]:+.1f}",
           f"fit on calibration: A={Ac:+.2f}  M={Mc:+.2f}",
           f"fit on all data:    A={Aa:+.2f}  M={Ma:+.2f}", "",
           "residual = engine - Drik shown time, seconds; ideal range [0, 60)", "", "## Calibration", "```"]
    out += summary(cal, *SHIPPED, "shipped") + summary(cal, Ac, Mc, "calibration fit") + ["```", "", "## Holdout", "```"]
    out += summary(ho, *SHIPPED, "shipped") + summary(ho, Ac, Mc, "calibration fit") + ["```", "", "## All data", "```"]
    out += summary(ev, *SHIPPED, "shipped") + summary(ev, Aa, Ma, "all-data fit") + ["```", "", "## Per-event, shipped", "```"]
    r = residuals(ev, *SHIPPED); r2 = residuals(ev, Aa, Ma)
    out += [f"{e[0]} {e[1]:9s} {e[2]:9s} shipped={a:+5.0f} refit={b:+5.0f}" for e, a, b in zip(ev, r, r2)] + ["```"]
    text = "\n".join(out)
    print(text)
    (ROOT / "validation/reports/anga_interval_fit.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
