"""Compare engine output with the Drik Panchang reference samples.

  .venv\\Scripts\\python validation\\compare_drik.py

Drik shows times to the minute only, so a difference is reported against the
displayed minute (engine - displayed).  Rounding to nearest gives -30..+30 s,
truncation gives 0..+60 s; anything beyond that is a real disagreement.
"""
import json
import re
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))

from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import compute_daily
from cities import CITIES

IST = ZoneInfo("Asia/Kolkata")
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
CITY = {c.id: c for c in CITIES}


def parse_time(s: str, d: date) -> datetime | None:
    """'06:49 AM' or '12:17 AM, Aug 17' -> aware IST datetime (minute precision)."""
    if s is None:
        return None
    m = re.match(r"(\d{1,2}):(\d{2}) (AM|PM)(?:, (\w{3}) (\d{1,2}))?$", s.strip())
    if not m:
        return None
    h, mi, ap, mon, day = int(m[1]) % 12, int(m[2]), m[3], m[4], m[5]
    if ap == "PM":
        h += 12
    dd = d
    if mon:
        dd = date(d.year, MONTHS[mon], int(day))
        if dd < d:
            dd = date(d.year + 1, MONTHS[mon], int(day))
    return datetime(dd.year, dd.month, dd.day, h, mi, tzinfo=IST)


def loc_time(iso: str) -> datetime:
    return datetime.fromisoformat(iso).astimezone(IST)


rows = []   # (label, kind, diff_seconds or None, note)


def add(label, kind, engine_dt, ref_dt, note=""):
    diff = (engine_dt - ref_dt).total_seconds() if engine_dt and ref_dt else None
    rows.append((label, kind, diff, note))


def main():
    data = json.loads((ROOT / "validation/reference/drik_panchang_samples.json").read_text())
    conv = sys.argv[1] if len(sys.argv) > 1 else "astronomical"
    print("convention:", conv)
    adapter = AstronomyAdapter(convention=conv)
    for s in data["samples"]:
        d = date.fromisoformat(s["date"])
        r = compute_daily(adapter, CITY[s["city"]], d)
        label = f"{s['city']} {s['date']}"
        add(label, "sunrise", loc_time(r["sun"]["sunrise"]["atUtc"]), parse_time(s["sunrise"], d))
        add(label, "sunset", loc_time(r["sun"]["sunset"]["atUtc"]), parse_time(s["sunset"], d))

        # Moon events: Drik uses the sunrise->next-sunrise window.
        sr, nsr = datetime.fromisoformat(r["dayStartAtUtc"]), datetime.fromisoformat(r["dayEndAtUtc"])
        loc = CITY[s["city"]]
        ev = adapter.rise_set("moon", loc.latitude, loc.longitude, sr, nsr)  # Drik window, same adapter convention
        for kind, key in (("rise", "moonrise"), ("set", "moonset")):
            e = next((t for t, k in ev if k == kind), None)
            ref = s[key]
            if ref.startswith("No "):
                rows.append((label, key, None, "ref none; engine " + ("none (OK)" if e is None else f"has {e.astimezone(IST):%H:%M} (MISMATCH)")))
            else:
                add(label, key, e.astimezone(IST) if e else None, parse_time(ref, d), "" if e else "engine none (MISMATCH)")

        for kind in ("tithi", "karana", "yoga", "nakshatra"):
            name, upto = s[kind]
            seg = r[kind]["atSunrise"]
            alias = {"Kinstughna": "Kimstughna", "Nagava": "Naga"}
            note = "" if seg["name"] == alias.get(name, name) else f"NAME MISMATCH engine={seg['name']}"
            if upto:
                add(label, kind + "_end", loc_time(seg["endsAtUtc"]), parse_time(upto, d), note)
            elif note:
                rows.append((label, kind + "_name", None, note))

    print(f"{'case':24s} {'quantity':14s} {'engine - Drik (s)':>18s}  note")
    for label, kind, diff, note in rows:
        print(f"{label:24s} {kind:14s} {'' if diff is None else f'{diff:+8.0f}':>18s}  {note}")
    print()
    for group, kinds in (("sunrise/sunset", ("sunrise", "sunset")), ("moonrise/moonset", ("moonrise", "moonset")),
                         ("tithi/karana end", ("tithi_end", "karana_end")), ("yoga end", ("yoga_end",)),
                         ("nakshatra end", ("nakshatra_end",))):
        v = [x[2] for x in rows if x[1] in kinds and x[2] is not None]
        if v:
            print(f"{group:18s} n={len(v):2d}  mean={statistics.mean(v):+7.1f}s  min={min(v):+6.0f}s  max={max(v):+6.0f}s")
    print("\nflags:", [(a, b, n) for a, b, _, n in rows if "MISMATCH" in n])


main()
