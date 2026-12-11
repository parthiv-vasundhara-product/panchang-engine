"""New cities vs Drik Panchang (pages read by hand through Chrome on 2026-12-09; 12-hour times converted to 24 h).
  .venv\\Scripts\\python validation\\compare_drik_cities.py
Drik prints whole minutes: sunrise/sunset/moon/Brahma/Rahu allowed 90 s; Tithi/Nakshatra/Yoga/Karana ends 120 s.
Moonrise/moonset: "None" means Drik printed "No Moonset" (the Panchang day sunrise->next sunrise has none)."""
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
# (city, date): sunrise, sunset, moonrise, moonset, brahma, rahu
DRIK = {
("surat", "2026-01-14"): ("07:19", "18:17", "04:29", "14:22", "05:34-06:26", "12:48-14:10"),
("jaipur", "2026-01-14"): ("07:17", "17:55", "04:32", "13:55", "05:30-06:24", "12:36-13:56"),
("pune", "2026-01-14"): ("07:10", "18:18", "04:18", "14:24", "05:27-06:18", "12:44-14:07"),
("lucknow", "2026-01-14"): ("06:57", "17:34", "04:10", "13:34", "05:10-06:03", "12:15-13:35"),
("hyderabad", "2026-01-14"): ("06:49", "18:01", "03:56", "14:07", "05:07-05:58", "12:25-13:49"),
("surat", "2025-02-26"): ("07:02", "18:42", "06:34", "17:01", "05:23-06:12", "12:52-14:19"),
("lucknow", "2025-02-26"): ("06:33", "18:06", "06:09", "16:17", "04:53-05:43", "12:19-13:46"),
("surat", "2025-07-29"): ("06:11", "19:19", "10:12", "22:17", "04:44-05:28", "16:02-17:40"),
("lucknow", "2025-07-29"): ("05:29", "18:56", "09:39", "21:42", "04:05-04:47", "15:34-17:15"),
("surat", "2026-08-28"): ("06:21", "18:58", "19:11", None, "04:50-05:36", "11:05-12:40"),
("lucknow", "2026-08-28"): ("05:44", "18:31", "18:41", None, "04:14-04:59", "10:31-12:07"),
("surat", "2027-03-22"): ("06:41", "18:50", "18:57", None, "05:06-05:54", "08:12-09:44"),
("lucknow", "2027-03-22"): ("06:09", "18:18", "18:25", None, "04:34-05:21", "07:40-09:11"),
}
# Panchang end times, identical for every city on a date: kind -> (name prefix, "MM-DD HH:MM")
ENDS = {
"2026-01-14": {"tithi": ("Ekad", "01-14 17:52"), "nakshatra": ("Anur", "01-15 03:03"), "yoga": ("Gand", "01-14 19:56"), "karana": ("Bala", "01-14 17:52")},
"2025-02-26": {"tithi": ("Trayo", "02-26 11:08"), "nakshatra": ("Shrav", "02-26 17:23"), "yoga": ("Parigh", "02-27 02:58"), "karana": ("Vanij", "02-26 11:08")},
"2025-07-29": {"tithi": ("Panch", "07-30 00:46"), "nakshatra": ("Uttara Ph", "07-29 19:27"), "yoga": ("Shiv", "07-30 03:05"), "karana": ("Bav", "07-29 12:00")},
"2026-08-28": {"tithi": ("Purn", "08-28 09:48"), "nakshatra": ("Shatab", "08-29 03:13"), "yoga": ("Atigan", "08-28 07:28"), "karana": ("Bav", "08-28 09:48")},
"2027-03-22": {"tithi": ("Purn", "03-22 16:13"), "nakshatra": ("Uttara Ph", "03-22 20:45"), "yoga": ("Gand", "03-22 14:04"), "karana": ("Bav", "03-22 16:13")},
}
L = lambda x: datetime.fromisoformat(x).astimezone(IST)
sec = lambda x: x.hour * 3600 + x.minute * 60 + x.second
hm = lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60
wrap = lambda s: (s + 43200) % 86400 - 43200


def main():
    a = AstronomyAdapter()
    ok = bad = 0
    shown = set()
    for (city, ds), (sr, ss, mr, ms, br, ra) in DRIK.items():
        d = date.fromisoformat(ds)
        lat, lon = CITIES[city]
        r = compute_daily(a, Location(id=city, latitude=lat, longitude=lon, timezone="Asia/Kolkata"), d)
        rows = []

        def rec(good, text):
            nonlocal ok, bad
            ok += good; bad += (not good)
            rows.append(f"  {'OK ' if good else 'BAD'} {text}")

        def chk(label, eng, ref, tol=90):
            diff = wrap(sec(eng) - hm(ref))
            rec(abs(diff) <= tol, f"{label:20s} engine {eng:%H:%M:%S}  Drik {ref}  ({diff:+.0f}s)")

        chk("sunrise", L(r["sun"]["sunrise"]["atUtc"]), sr)
        chk("sunset", L(r["sun"]["sunset"]["atUtc"]), ss)
        for key, ref in (("moonrise", mr), ("moonset", ms)):
            blk = r["moon"][key]
            if ref is None:
                rec(blk["status"] != "available", f"{key:20s} engine {blk['status']}  Drik none")
            elif blk["status"] != "available":
                rec(False, f"{key:20s} engine unavailable  Drik {ref}")
            else:
                chk(key, L(blk["atUtc"]), ref)
        tm = {t["type"]: t for t in r["timings"]}
        for key, ref in (("brahma_muhurta", br), ("rahu_kaal", ra)):
            for lab, k, i in ((key + " start", "startsAt", 0), (key + " end", "endsAt", 1)):
                t = tm[key]
                chk(lab, L(t[k + "Utc"] if k + "Utc" in t else t[k + "Local"]), ref.split("-")[i])
        if ds not in shown:
            shown.add(ds)
            for kind, (name, end) in ENDS[ds].items():
                t = datetime(d.year, int(end[:2]), int(end[3:5]), int(end[6:8]), int(end[9:11]), tzinfo=IST)
                if t.month < d.month - 6:
                    t = t.replace(year=d.year + 1)
                near = min(r[kind]["intervals"], key=lambda i: abs((L(i["endsAtUtc"]) - t).total_seconds()))
                diff = (L(near["endsAtUtc"]) - t).total_seconds()
                rec(abs(diff) <= 120 and near["name"].lower().startswith(name.lower()[:4]),
                    f"{kind:20s} {near['name']} ends {L(near['endsAtUtc']):%m-%d %H:%M:%S}  Drik {name} {end}  ({diff:+.0f}s)")
        nb = sum(x.startswith("  BAD") for x in rows)
        print(f"{city:10s} {ds}  {'ALL OK' if not nb else str(nb) + ' DIFFERENCES'}")
        for x in rows:
            if x.startswith("  BAD") or "-v" in sys.argv:
                print(x)
    print(f"\n{ok} checks OK, {bad} BAD over {len(DRIK)} city-days")


if __name__ == "__main__":
    main()
