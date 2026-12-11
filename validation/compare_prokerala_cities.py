"""5 cities x 5 dates vs Prokerala (scraped 2026-12-09, city chosen by GeoNames id).
  .venv\\Scripts\\python validation\\compare_prokerala_cities.py [-v]
Sunrise was not captured. Rahu Kaal depends on sunrise and Prokerala's sunrise is ~3.7 min later than ours, so Rahu
gets 6 min. Sunset/Moonrise/Moonset/Varjyam/Amrit 3 min; Tithi/Nakshatra/Karana/Yoga end times 2 min."""
import difflib
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import Location, compute_daily

IST = ZoneInfo("Asia/Kolkata")
CITIES = {"surat": (21.19594, 72.83023), "jaipur": (26.91962, 75.78781), "pune": (18.51957, 73.85535),
          "lucknow": (26.83928, 80.92313), "hyderabad": (17.38405, 78.45636)}
# date: (purnimanta, amanta, vikram, shaka, ritu, tithi, nakshatra, karana, yoga, varjyam, amrit)
S = {
"2025-02-26": ("Phalguna","Magha",2081,1946,"Vasant",[("Trayodashi","02-26 11:08"),("Chaturdashi","02-27 08:54")],[("Shravana","02-26 17:23"),("Dhanishta","02-27 15:43")],[("Vanija","02-26 11:08"),("Vishti","02-26 22:05"),("Shakuni","02-27 08:55")],[("Parigha","02-27 02:57"),("Siva","02-27 23:40")],["21:06-22:35"],["07:27-08:59","06:02-07:31"]),
"2025-07-29": ("Sravana","Sravana",2082,1947,"Varsha",[("Panchami","07-30 00:46"),("Shashthi","07-31 02:41")],[("Uttara Phalguni","07-29 19:27"),("Hasta","07-30 21:53")],[("Bava","07-29 12:01"),("Balava","07-30 00:47"),("Kaulava","07-30 13:41")],[("Siva","07-30 03:04"),("Siddha","07-31 03:40")],["04:42-06:28"],["11:41-13:25"]),
"2026-01-14": ("Magha","Pausa",2082,1947,"Shishir",[("Ekadashi","01-14 17:53"),("Dwadashi","01-15 20:16")],[("Anuradha","01-15 03:03"),("Jyeshta","01-16 05:47")],[("Balava","01-14 17:53"),("Kaulava","01-15 07:07")],[("Ganda","01-14 19:55"),("Vridhi","01-15 20:37")],[],["15:22-17:10"]),
"2026-08-28": ("Sravana","Sravana",2083,1948,"Sharad",[("Purnima","08-28 09:48"),("Pratipada","08-29 09:57")],[("Shatabhisha","08-29 03:13"),("Purva Bhadrapada","08-30 03:42")],[("Bava","08-28 09:48"),("Balava","08-28 21:56"),("Kaulava","08-29 09:57")],[("Atiganda","08-28 07:27"),("Sukarman","08-29 06:35")],["09:44-11:24"],["19:43-21:23"]),
"2027-03-22": ("Phalguna","Phalguna",2083,1948,"Vasant",[("Purnima","03-22 16:13"),("Pratipada","03-23 14:28")],[("Uttara Phalguni","03-22 20:45"),("Hasta","03-23 19:49")],[("Bava","03-22 16:13"),("Balava","03-23 03:17"),("Kaulava","03-23 14:28")],[("Ganda","03-22 14:03"),("Vridhi","03-23 11:27")],["04:49-06:21"],["13:57-15:28"]),
}
# (city, date): (sunset, moonrise, moonset, rahu)
T = {
("surat","2025-02-26"):("18:37","05:46","17:05","12:51-14:18"), ("surat","2025-07-29"):("19:15","10:08","22:20","16:00-17:37"),
("surat","2026-01-14"):("18:12","03:30","14:25","12:47-14:08"), ("surat","2026-08-28"):("18:54","19:07","07:10","11:06-12:39"),
("surat","2027-03-22"):("18:46","18:52","06:56","08:15-09:45"),
("jaipur","2025-02-26"):("18:21","05:45","16:42","12:39-14:05"), ("jaipur","2025-07-29"):("19:12","09:56","22:07","15:52-17:32"),
("jaipur","2026-01-14"):("17:49","03:31","13:59","12:35-13:54"), ("jaipur","2026-08-28"):("18:47","18:58","06:56","10:53-12:28"),
("jaipur","2027-03-22"):("18:34","18:42","06:40","08:03-09:33"),
("pune","2025-02-26"):("18:35","05:37","17:05","12:47-14:14"), ("pune","2025-07-29"):("19:06","10:03","22:17","15:53-17:30"),
("pune","2026-01-14"):("18:13","03:19","14:27","12:43-14:05"), ("pune","2026-08-28"):("18:48","19:01","07:07","11:02-12:35"),
("pune","2027-03-22"):("18:42","18:47","06:53","08:11-09:41"),
("lucknow","2025-02-26"):("18:01","05:24","16:21","12:19-13:44"), ("lucknow","2025-07-29"):("18:51","09:34","21:46","15:32-17:12"),
("lucknow","2026-01-14"):("17:29","03:09","13:38","12:15-13:33"), ("lucknow","2026-08-28"):("18:27","18:37","06:34","10:32-12:07"),
("lucknow","2027-03-22"):("18:14","18:21","06:19","07:42-09:12"),
("hyderabad","2025-02-26"):("18:18","05:16","16:47","12:28-13:56"), ("hyderabad","2025-07-29"):("18:46","09:44","21:59","15:34-17:10"),
("hyderabad","2026-01-14"):("17:56","02:58","14:11","12:25-13:48"), ("hyderabad","2026-08-28"):("18:29","18:41","06:48","10:44-12:17"),
("hyderabad","2027-03-22"):("18:23","18:27","06:35","07:52-09:22"),
}
SPELL = {"shashthi": "shashti", "jyeshta": "jyeshtha", "vridhi": "vriddhi", "siva": "shiva", "sravana": "shravana",
         "pausa": "pausha", "vasant": "vasanta", "sharad": "sharada", "shishir": "shishira", "sukarman": "sukarma"}
norm = lambda s: SPELL.get(s.lower().strip(), s.lower().strip())
same = lambda a, b: norm(a) == norm(b) or difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() >= 0.85
L = lambda x: datetime.fromisoformat(x).astimezone(IST)
wrap = lambda s: (s + 43200) % 86400 - 43200          # clock-time difference modulo one day
secs = lambda x: x.hour * 3600 + x.minute * 60 + x.second
hm = lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60


def get(t, k):
    return L(t[k + "Utc"] if k + "Utc" in t else t[k + "Local"])


def main():
    a = AstronomyAdapter()
    ok = bad = 0
    out = []
    for (city, ds), (ss, mr, ms, rahu) in T.items():
        d = date.fromisoformat(ds)
        lat, lon = CITIES[city]
        r = compute_daily(a, Location(id=city, latitude=lat, longitude=lon, timezone="Asia/Kolkata"), d)
        pm, am_, vs, sh, ritu, nt, nn, nk, ny, varj, amr = S[ds]
        res = []

        def chk(label, good, detail):
            nonlocal ok, bad
            ok += good; bad += (not good)
            res.append(f"{'OK ' if good else 'BAD'} {label} {detail}")

        m = r["masa"]
        chk("masa", same(m["amanta"]["name"], am_) and same(m["purnimanta"]["name"], pm),
            f"{m['amanta']['name']}/{m['purnimanta']['name']} vs {am_}/{pm}")
        chk("samvat", (m["samvat"]["vikramChaitradi"], m["samvat"]["shaka"]) == (vs, sh), f"{m['samvat']['vikramChaitradi']}/{m['samvat']['shaka']}")
        chk("ritu", same(r["season"]["drikRitu"], ritu), r["season"]["drikRitu"])
        for kind, ref in (("tithi", nt), ("nakshatra", nn), ("karana", nk), ("yoga", ny)):
            for n, s in ref:
                t = datetime(d.year, int(s[:2]), int(s[3:5]), int(s[6:8]), int(s[9:11]), tzinfo=IST)
                if t.month < d.month - 6:
                    t = t.replace(year=d.year + 1)
                near = min(r[kind]["intervals"], key=lambda i: abs((L(i["endsAtUtc"]) - t).total_seconds()))
                diff = (L(near["endsAtUtc"]) - t).total_seconds()
                chk(f"{kind} {n}", abs(diff) <= 120 and same(near["name"], n), f"{diff:+.0f}s")
        for label, key, ref in (("sunset", "sunset", ss), ("moonrise", "moonrise", mr), ("moonset", "moonset", ms)):
            blk = r["sun"][key] if key in r["sun"] else r["moon"][key]
            if blk["status"] != "available":
                chk(label, False, "unavailable"); continue
            e = L(blk["atUtc"])
            diff = wrap(secs(e) - hm(ref))
            chk(label, abs(diff) <= 180, f"{e:%H:%M:%S} vs {ref} ({diff:+.0f}s)")
        rs = next(t for t in r["timings"] if t["type"] == "rahu_kaal")
        s0, e0 = rahu.split("-")
        es, ee = get(rs, "startsAt"), get(rs, "endsAt")
        d1, d2 = wrap(secs(es) - hm(s0)), wrap(secs(ee) - hm(e0))
        chk("rahu kaal", abs(d1) <= 360 and abs(d2) <= 360, f"{es:%H:%M}-{ee:%H:%M} vs {rahu} ({d1:+.0f}s/{d2:+.0f}s)")
        for kind, refs in (("varjyam", varj), ("amrit_kaal", amr)):
            eng = [t for t in r["timings"] if t["type"] == kind]
            for ref in refs:
                p0, p1 = ref.split("-")
                best = None
                for t in eng:
                    q = (wrap(secs(get(t, "startsAt")) - hm(p0)), wrap(secs(get(t, "endsAt")) - hm(p1)))
                    if best is None or abs(q[0]) < abs(best[0]):
                        best = q
                chk(f"{kind} {ref}", best is not None and abs(best[0]) <= 180 and abs(best[1]) <= 180,
                    "no engine window" if best is None else f"({best[0]:+.0f}s/{best[1]:+.0f}s)")
        nb = sum(x.startswith("BAD") for x in res)
        out.append(f"{city:10s} {ds} {'ALL OK' if not nb else str(nb) + ' DIFFERENCES'}")
        if nb or "-v" in sys.argv:
            out += ["    " + x for x in res if x.startswith("BAD") or "-v" in sys.argv]
    print("\n".join(out)); print(f"\n{ok} checks OK, {bad} BAD over {len(T)} city-days")


if __name__ == "__main__":
    main()
