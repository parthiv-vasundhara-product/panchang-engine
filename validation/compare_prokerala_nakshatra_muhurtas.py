"""Varjyam and Amrit Kaal vs Prokerala (Ujjain, 20 days 2025-2027; 2027-12-12 was not captured).

  .venv\\Scripts\\python validation\\compare_prokerala_nakshatra_muhurtas.py [convention]

Each interval the engine produces for the Panchang day (sunrise -> next sunrise) must match a Prokerala interval
within 180 s (Prokerala prints whole minutes, and its nakshatra end times differ from ours by up to ~1 min); and
the number of intervals must agree."""
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from compare_prokerala import D, IST, UJJAIN
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import compute_daily

# date: (Varjyam intervals, Amrit Kaal intervals) as printed by Prokerala
V = {
"2025-01-10": (["04:54-06:25"], ["11:29-12:59"]),
"2025-02-26": (["21:06-22:35"], ["07:27-08:59", "06:02-07:31"]),
"2025-05-12": (["12:33-14:20"], ["23:18-01:05"]),
"2025-06-25": (["18:24-19:52"], ["23:42-01:11"]),
"2025-07-29": (["04:42-06:28"], ["11:41-13:25"]),
"2025-11-15": (["05:12-06:57"], ["15:40-17:25"]),
"2025-12-21": (["11:51-13:36"], ["22:20-00:05"]),
"2026-01-14": ([], ["15:22-17:10"]),
"2026-02-17": (["04:28-06:04"], ["10:39-12:17"]),
"2026-06-15": (["02:30-03:54"], ["11:27-12:51"]),
"2026-07-20": (["03:42-05:25"], ["12:54-14:34"]),
"2026-08-28": (["09:44-11:24"], ["19:43-21:23"]),
"2026-11-12": (["23:18-01:06"], []),
"2026-12-25": (["12:18-13:42", "05:57-07:22"], ["20:57-22:21"]),
"2027-01-19": (["11:37-13:04", "23:53-01:18"], ["15:58-17:25"]),
"2027-03-22": (["04:49-06:21"], ["13:57-15:28"]),
"2027-04-30": ([], ["11:36-13:23"]),
"2027-07-13": (["05:52-07:34", "05:40-07:24"], ["16:01-17:42"]),
"2027-08-24": (["00:32-02:07"], ["07:43-09:21"]),
"2027-11-18": (["14:34-16:04"], ["23:34-01:05"]),
}


def at(d: date, s: str, after: datetime) -> datetime:
    h, m = map(int, s.split(":"))
    t = datetime(d.year, d.month, d.day, h, m, tzinfo=IST)
    while t < after:
        t += timedelta(days=1)
    return t


def main():
    conv = sys.argv[1] if len(sys.argv) > 1 else "drik-v1"
    a = AstronomyAdapter(convention=conv)
    ok = bad = 0
    diffs = []
    for ds, (var, amr) in V.items():
        d = date.fromisoformat(ds)
        r = compute_daily(a, UJJAIN, d)
        sr = datetime.fromisoformat(r["dayStartAtUtc"]).astimezone(IST)
        for kind, ref in (("varjyam", var), ("amrit_kaal", amr)):
            eng = [t for t in r["timings"] if t["type"] == kind]
            line = []
            n_ok = len(eng) == len(ref)
            ok += n_ok; bad += (not n_ok)
            line.append(f"{'OK ' if n_ok else 'BAD'} count engine={len(eng)} Prokerala={len(ref)}")
            pk = [(at(d, i.split('-')[0], sr), None) for i in ref]
            pk = [(s, at(d, i.split('-')[1], s)) for (s, _), i in zip(pk, ref)]
            for t in eng:
                es, ee = datetime.fromisoformat(t["startsAtLocal"]), datetime.fromisoformat(t["endsAtLocal"])
                near = min(pk, key=lambda p: abs(((p[0] - es).total_seconds() + 43200) % 86400 - 43200), default=None)
                if near is None:
                    continue
                day = 86400.0   # Prokerala prints clock times only: compare modulo one day
                ds_ = (es - near[0]).total_seconds(); ds_ = (ds_ + day / 2) % day - day / 2
                de_ = (ee - near[1]).total_seconds(); de_ = (de_ + day / 2) % day - day / 2
                g = abs(ds_) <= 180 and abs(de_) <= 180
                ok += g; bad += (not g)
                diffs += [ds_, de_]
                line.append(f"{'OK ' if g else 'BAD'} {t['nakshatra']} {es:%H:%M:%S}-{ee:%H:%M:%S} vs {near[0]:%H:%M}-{near[1]:%H:%M} ({ds_:+.0f}s/{de_:+.0f}s)")
            if any(x.startswith("BAD") for x in line):
                print(ds, kind); print("    " + "\n    ".join(line))
    print(f"\nconvention {conv}: {ok} checks OK, {bad} BAD; start/end difference mean {statistics.mean(diffs):+.0f}s, "
          f"min {min(diffs):+.0f}s, max {max(diffs):+.0f}s (n={len(diffs)})")


if __name__ == "__main__":
    main()
