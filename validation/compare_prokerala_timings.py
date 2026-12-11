"""Rahu Kaal / Yamaganda / Gulika / Abhijit / Brahma Muhurta / Choghadiya vs Prokerala (Ujjain), 22 days.

  .venv\\Scripts\\python validation\\compare_prokerala_timings.py

Test A (rules only): feed PROKERALA's own sunrise, sunset and next sunrise into our rule tables, so the
horizon-convention difference (~4 min) is removed and only the rules are tested.  OK if within 61 s.
Test B (end to end): the engine's own sunrise/sunset are used -> shows the real-world offset.
Times are 'H:MM AM/PM - H:MM AM/PM' strings from the site, transcribed to 24h here."""
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from compare_prokerala import D, IST, UJJAIN
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import compute_daily
from app.timings.timings import compute_timings

# date: (rahu, yamaganda, gulika, abhijit or None, brahma, next sunrise)
T = {
"2025-01-10": ("11:14-12:34","15:14-16:34","08:34-09:54","12:13-12:55","05:38-06:26","07:14"),
"2025-02-26": ("12:39-14:05","08:20-09:47","11:13-12:39",None,"05:17-06:05","06:53"),
"2025-05-12": ("07:29-09:07","10:45-12:23","14:01-15:39","11:57-12:49","04:14-05:02","05:50"),
"2025-06-25": ("12:29-14:10","07:27-09:08","10:48-12:29",None,"04:11-04:59","05:47"),
"2025-07-29": ("15:49-17:28","09:16-10:55","12:33-14:11","12:07-12:59","04:24-05:12","06:00"),
"2025-11-15": ("09:28-10:49","13:33-14:54","06:44-08:06","11:49-12:33","05:09-05:57","06:45"),
"2025-12-21": ("16:22-17:41","12:24-13:44","15:03-16:22","12:03-12:46","05:32-06:20","07:08"),
"2026-01-14": ("12:35-13:56","08:34-09:55","11:15-12:35",None,"05:38-06:25","07:14"),
"2026-02-17": ("15:30-16:55","09:51-11:16","12:40-14:05","12:18-13:03","05:24-06:12","07:01"),
"2026-06-15": ("07:25-09:06","10:46-12:27","14:07-15:48","12:00-12:54","04:09-04:57","05:45"),
"2026-07-20": ("07:35-09:14","10:54-12:33","14:12-15:51","12:06-12:59","04:20-05:08","05:56"),
"2026-08-28": ("10:54-12:28","15:36-17:10","07:45-09:19","12:03-12:53","04:35-05:23","06:11"),
"2026-11-12": ("13:33-14:55","06:42-08:04","09:26-10:48","11:49-12:32","05:07-05:55","06:43"),
"2026-12-25": ("11:07-12:26","15:05-16:24","08:28-09:48","12:05-12:47","05:33-06:21","07:10"),
"2027-01-19": ("15:19-16:39","09:55-11:16","12:37-13:58","12:15-12:58","05:37-06:25","07:14"),
"2027-03-22": ("08:03-09:33","11:03-12:33","14:04-15:34","12:09-12:57","04:56-05:44","06:32"),
"2027-04-30": ("10:47-12:24","15:36-17:13","07:34-09:11","11:58-12:49","04:21-05:09","05:57"),
"2027-07-13": ("15:52-17:32","09:12-10:52","12:32-14:12","12:05-12:59","04:17-05:05","05:53"),
"2027-08-24": ("15:38-17:13","09:19-10:54","12:29-14:04","12:04-12:54","04:34-05:22","06:10"),
"2027-11-18": ("13:33-14:54","06:46-08:07","09:29-10:50","11:50-12:33","05:10-05:58","06:46"),
"2027-12-12": ("16:18-17:38","12:20-13:39","14:59-16:18","11:59-12:41","05:27-06:15","07:03"),
}
# Prokerala Choghadiya: day (8 slots from sunrise) and night (8 slots from sunset), by weekday Mon..Sun.
# Read from the site: Mon A C... (U=Udveg C=Char/Chal L=Labh A=Amrut/Amrit K=Kaal S=Shubh R=Rog)
PK_DAY = {0: "AKSRUCLA", 1: "RUCLAKSR", 2: "LAKSRUCL", 3: "SRUCLAKS", 4: "CLAKSRUC", 5: "KSRUCLAK", 6: "UCLAKSRU"}
PK_NIGHT = {0: "CRKLUSAC", 1: "KLUSACRK", 2: "UTSACRKL".replace("T", "") if False else "USACRKLU",
            3: "ACRKLUSA", 4: "RKLUSACR", 5: "LUSACRKL", 6: "SACRKLUS"}
ENGINE_LETTER = {"Udveg": "U", "Chal": "C", "Labh": "L", "Amrit": "A", "Kaal": "K", "Shubh": "S", "Rog": "R"}
LABEL = {"rahu_kaal": 0, "yamaganda": 1, "gulika_kaal": 2, "abhijit_muhurta": 3, "brahma_muhurta": 4}


def hm(d: date, s: str, ref: datetime | None = None) -> datetime:
    h, m = map(int, s.split(":"))
    base = datetime(d.year, d.month, d.day, h, m, tzinfo=IST)
    if ref is not None:
        base = min((base + timedelta(days=k) for k in (-1, 0, 1)), key=lambda c: abs((c - ref).total_seconds()))
    return base


def pk_sun(d: date, s: str) -> datetime:
    return hm(d, s)


def main():
    a = AstronomyAdapter()
    okA = badA = 0
    offsets_B = {k: [] for k in LABEL}
    bad = []
    for ds, (rahu, yama, gul, abh, brahma, ns) in T.items():
        d = date.fromisoformat(ds)
        sr, ss = D[ds][0], D[ds][1]
        sunrise, sunset = pk_sun(d, sr), pk_sun(d, ss)
        nsunrise = hm(d + timedelta(days=1), ns)
        pk = {"rahu_kaal": rahu, "yamaganda": yama, "gulika_kaal": gul, "abhijit_muhurta": abh, "brahma_muhurta": brahma}
        items = compute_timings(d.weekday(), sunrise, sunset, nsunrise)
        by = {i["type"]: i for i in items if i["type"] in LABEL}
        line = []
        for kind, txt in pk.items():
            e = by.get(kind)
            if txt is None:
                good = e is None
                okA += good; badA += (not good)
                if not good:
                    bad.append(f"{ds} {kind}: Prokerala shows NIL, engine gives {e['startsAt']:%H:%M}-{e['endsAt']:%H:%M}")
                line.append(f"{'OK ' if good else 'BAD'} {kind}: Prokerala NIL, engine {'none' if e is None else 'has one'}")
                continue
            s0, e0 = txt.split("-")
            ps, pe = hm(d, s0, e["startsAt"]), hm(d, e0, e["endsAt"])
            ds_, de_ = (e["startsAt"] - ps).total_seconds(), (e["endsAt"] - pe).total_seconds()
            good = abs(ds_) <= 61 and abs(de_) <= 61
            okA += good; badA += (not good)
            if not good:
                bad.append(f"{ds} {kind}: engine {e['startsAt']:%H:%M:%S}-{e['endsAt']:%H:%M:%S} vs {txt} ({ds_:+.0f}s/{de_:+.0f}s)")
            line.append(f"{'OK ' if good else 'BAD'} {kind} {e['startsAt']:%H:%M:%S}-{e['endsAt']:%H:%M:%S} vs {txt}")
        # Choghadiya names + boundaries
        cho = [i for i in items if i["type"] == "choghadiya"]
        day = "".join(ENGINE_LETTER[i["name"]] for i in cho if i["period"] == "day")
        night = "".join(ENGINE_LETTER[i["name"]] for i in cho if i["period"] == "night")
        gd, gn = day == PK_DAY[d.weekday()], night == PK_NIGHT[d.weekday()]
        first = [i for i in cho if i["period"] == "day"][0]["startsAt"]
        last = [i for i in cho if i["period"] == "night"][-1]["endsAt"]
        gb = abs((first - sunrise).total_seconds()) <= 61 and abs((last - nsunrise).total_seconds()) <= 61
        for label, g in (("choghadiya day order", gd), ("choghadiya night order", gn), ("choghadiya boundaries", gb)):
            okA += g; badA += (not g)
            if not g: bad.append(f"{ds} {label}: engine {day}/{night} vs Prokerala {PK_DAY[d.weekday()]}/{PK_NIGHT[d.weekday()]}")
            line.append(f"{'OK ' if g else 'BAD'} {label}")
        # Test B: end to end
        r = compute_daily(a, UJJAIN, d)
        for t in r["timings"]:
            if t["type"] in LABEL and pk[t["type"]]:
                p0 = hm(d, pk[t["type"]].split("-")[0], datetime.fromisoformat(t["startsAtLocal"]))
                offsets_B[t["type"]].append((datetime.fromisoformat(t["startsAtLocal"]) - p0).total_seconds())
        print(f"{ds} {d:%a}: " + ("ALL OK" if all(x.startswith("OK") for x in line) else "DIFFERENCES"))
        if "-v" in sys.argv or any(x.startswith("BAD") for x in line):
            print("    " + "\n    ".join(line))
    print(f"\nTEST A (rules, Prokerala's own sunrise/sunset): {okA} OK, {badA} BAD")
    print("\n".join(bad))
    print("\nTEST B (engine end to end; engine start minus Prokerala start, s):")
    for k, v in offsets_B.items():
        print(f"  {k:16s} n={len(v)} mean={statistics.mean(v):+.0f} min={min(v):+.0f} max={max(v):+.0f}")


if __name__ == "__main__":
    main()
