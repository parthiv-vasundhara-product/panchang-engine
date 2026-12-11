"""Everything on Drik's day-panchang page for Surat on 5 dates, in one pass (pages read through Chrome on 2026-12-09):
month/samvat/ritu, then Yamaganda, Gulika, Abhijit, Dur Muhurta, Amrit Kalam, Varjyam windows; the sunrise/sunset/moon,
Brahma, Rahu and Tithi/Nakshatra/Yoga/Karana checks come from compare_drik_cities.py (run first).
  .venv\\Scripts\\python validation\\compare_drik_all.py
Window tolerance 90 s; Varjyam/Amrit Kalam 180 s (they inherit nakshatra end-time rounding). Each Drik window must be
matched by an engine window; extra engine windows Drik does not print are reported, not failed."""
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
import compare_drik_cities as base
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import Location, compute_daily

IST = ZoneInfo("Asia/Kolkata")
# date: (purnimanta, amanta, vikram, shaka, ritu, {type: [windows]})   (Surat, 24 h)
S = {
"2025-02-26": ("Phalguna", "Magha", 2081, 1946, "Vasant", {"yamaganda": ["08:29-09:57"], "gulika_kaal": ["11:24-12:52"], "abhijit_muhurta": [],
    "dur_muhurta": ["12:28-13:15"], "amrit_kaal": ["07:28-09:00"], "varjyam": ["21:06-22:36"]}),
"2025-07-29": ("Shravana", "Shravana", 2082, 1947, "Varsha", {"yamaganda": ["09:28-11:07"], "gulika_kaal": ["12:45-14:24"], "abhijit_muhurta": ["12:19-13:11"],
    "dur_muhurta": ["08:49-09:41"], "amrit_kaal": ["11:42-13:25"], "varjyam": ["04:42-06:28"]}),
"2026-01-14": ("Magha", "Pausha", 2082, 1947, "Shishir", {"yamaganda": ["08:41-10:03"], "gulika_kaal": ["11:25-12:48"], "abhijit_muhurta": [],
    "dur_muhurta": ["12:26-13:10"], "amrit_kaal": ["15:23-17:10"], "varjyam": []}),
"2026-08-28": ("Shravana", "Shravana", 2083, 1948, "Sharad", {"yamaganda": ["15:49-17:24"], "gulika_kaal": ["07:56-09:30"], "abhijit_muhurta": ["12:15-13:05"],
    "dur_muhurta": ["08:53-09:43", "13:05-13:56"], "amrit_kaal": ["19:44-21:23"], "varjyam": ["09:45-11:24"]}),
"2027-03-22": ("Phalguna", "Phalguna", 2083, 1948, "Vasant", {"yamaganda": ["11:15-12:46"], "gulika_kaal": ["14:17-15:48"], "abhijit_muhurta": ["12:21-13:10"],
    "dur_muhurta": ["13:10-13:59", "15:36-16:24"], "amrit_kaal": ["13:58-15:28"], "varjyam": ["04:50-06:22"]}),
}
SPELL = {"vasant": "vasanta", "shishir": "shishira", "sharad": "sharada", "pausa": "pausha"}
n = lambda s: SPELL.get(s.lower(), s.lower())
wrap = base.wrap
sec = base.sec
hm = base.hm


def get(t, k):
    return base.L(t[k + "Utc"] if k + "Utc" in t else t[k + "Local"])


def main():
    base.main()
    print("\n=== extra fields (Surat) ===")
    a = AstronomyAdapter()
    ok = bad = 0
    lat, lon = base.CITIES["surat"]
    for ds, (pm, am, vs, sh, ritu, wins) in S.items():
        r = compute_daily(a, Location(id="surat", latitude=lat, longitude=lon, timezone="Asia/Kolkata"), date.fromisoformat(ds))
        rows = []

        def rec(good, text):
            nonlocal ok, bad
            ok += good; bad += (not good)
            rows.append(f"  {'OK ' if good else 'BAD'} {text}")

        m = r["masa"]
        rec(n(m["purnimanta"]["name"]).startswith(n(pm)[:5]) and n(m["amanta"]["name"]).startswith(n(am)[:5]),
            f"month engine {m['purnimanta']['name']}/{m['amanta']['name']}  Drik {pm}/{am}")
        rec((m["samvat"]["vikramChaitradi"], m["samvat"]["shaka"]) == (vs, sh), f"samvat engine {m['samvat']['vikramChaitradi']}/{m['samvat']['shaka']}  Drik {vs}/{sh}")
        rec(n(r["season"]["drikRitu"]) == n(ritu), f"ritu engine {r['season']['drikRitu']}  Drik {ritu}")
        for kind, refs in wins.items():
            eng = [t for t in r["timings"] if t["type"] == kind]
            tol = 180 if kind in ("varjyam", "amrit_kaal") else 90
            if not refs:
                rec(not eng or kind == "varjyam" and False or not eng, f"{kind} engine {len(eng)} windows  Drik none")
                continue
            used = set()
            for ref in refs:
                p0, p1 = ref.split("-")
                best = min(((wrap(sec(get(t, 'startsAt')) - hm(p0)), wrap(sec(get(t, 'endsAt')) - hm(p1)), i) for i, t in enumerate(eng)),
                           key=lambda q: abs(q[0]), default=None)
                good = best is not None and abs(best[0]) <= tol and abs(best[1]) <= tol
                if best:
                    used.add(best[2])
                rec(good, f"{kind} Drik {ref}  " + ("no engine window" if best is None else f"({best[0]:+.0f}s/{best[1]:+.0f}s)"))
            extra = [f"{get(t, 'startsAt'):%H:%M}-{get(t, 'endsAt'):%H:%M}" for i, t in enumerate(eng) if i not in used]
            if extra:
                rows.append(f"      note: engine also has {kind} {', '.join(extra)} (not printed by Drik on this page)")
        nb = sum(x.startswith("  BAD") for x in rows)
        print(f"surat      {ds}  {'ALL OK' if not nb else str(nb) + ' DIFFERENCES'}")
        for x in rows:
            if x.startswith("  BAD") or x.startswith("      note") or "-v" in sys.argv:
                print(x)
    print(f"\nextra fields: {ok} OK, {bad} BAD")


if __name__ == "__main__":
    main()
