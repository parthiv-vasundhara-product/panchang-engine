"""One-by-one comparison of every field for each of the 22 Prokerala days (Ujjain), 2025-2027.
  .venv\\Scripts\\python validation\\compare_prokerala_full.py [convention] [-v]
Checks per day: weekday, Tithi/Nakshatra/Karana/Yoga NAME at sunrise + every end time (OK if |diff| <= 120 s and
same name), Amanta/Purnimanta month, Vikram/Shaka year, Ritu.  Sunrise is shown for information only
(Prokerala uses a different horizon convention)."""
import difflib
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from compare_prokerala import D, IST, UJJAIN, dt
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import compute_daily

# names parallel to the end-time lists in D, then (purnimanta, amanta, vikram, shaka, ritu, weekday)
N = {
"2025-01-10": (["Ekadashi","Dwadashi"],["Krithika","Rohini"],["Vishti","Bava","Balava"],["Subha","Sukla"],"Pausa","Pausa",2081,1946,"Shishir","Friday"),
"2025-02-26": (["Trayodashi","Chaturdashi"],["Shravana","Dhanishta"],["Vanija","Vishti","Shakuni"],["Parigha","Siva"],"Phalguna","Magha",2081,1946,"Vasant","Wednesday"),
"2025-05-12": (["Purnima","Pratipada"],["Swati","Vishaka"],["Vishti","Bava","Balava"],["Variyan"],"Vaisakha","Vaisakha",2082,1947,"Grishma","Monday"),
"2025-06-25": (["Amavasya","Pratipada"],["Mrigashirsha","Ardra"],["Naga","Kimstughna","Bava"],["Ganda","Vridhi","Dhruva"],"Ashadha","Jyeshta",2082,1947,"Varsha","Wednesday"),
"2025-07-29": (["Panchami","Shashthi"],["Uttara Phalguni","Hasta"],["Bava","Balava","Kaulava"],["Siva","Siddha"],"Sravana","Sravana",2082,1947,"Varsha","Tuesday"),
"2025-11-15": (["Ekadashi","Dwadashi"],["Uttara Phalguni","Hasta"],["Bava","Balava","Kaulava"],["Vishkambha"],"Agrahayana","Kartika",2082,1947,"Hemant","Saturday"),
"2025-12-21": (["Pratipada","Dwitiya"],["Purva Ashadha","Uttara Ashadha"],["Bava","Balava","Kaulava"],["Vridhi","Dhruva"],"Pausa","Pausa",2082,1947,"Hemant","Sunday"),
"2026-01-14": (["Ekadashi","Dwadashi"],["Anuradha","Jyeshta"],["Balava","Kaulava","Taitila"],["Ganda","Vridhi"],"Magha","Pausa",2082,1947,"Shishir","Wednesday"),
"2026-02-17": (["Amavasya","Pratipada"],["Dhanishta","Shatabhisha"],["Naga","Kimstughna","Bava"],["Parigha","Siva"],"Phalguna","Magha",2082,1947,"Shishir","Tuesday"),
"2026-03-15": (["Ekadashi","Dwadashi"],["Shravana","Dhanishta"],["Balava","Kaulava","Taitila"],["Parigha","Siva"],"Chaitra","Phalguna",2082,1947,"Vasant","Sunday"),
"2026-06-15": (["Amavasya","Pratipada","Dwitiya"],["Mrigashirsha","Ardra"],["Naga","Kimstughna","Bava","Balava"],["Soola","Ganda","Vridhi"],"Jyeshta","Jyeshta",2083,1948,"Grishma","Monday"),
"2026-07-20": (["Saptami","Ashtami"],["Hasta","Chitra"],["Garija","Vanija","Vishti"],["Siva","Siddha"],"Ashadha","Ashadha",2083,1948,"Varsha","Monday"),
"2026-08-28": (["Purnima","Pratipada"],["Shatabhisha","Purva Bhadrapada"],["Bava","Balava","Kaulava"],["Atiganda","Sukarman"],"Sravana","Sravana",2083,1948,"Sharad","Friday"),
"2026-11-12": (["Tritiya","Chaturthi"],["Jyeshta","Moola"],["Garija","Vanija"],["Sukarman","Dhrithi"],"Kartika","Kartika",2083,1948,"Hemant","Thursday"),
"2026-12-25": (["Dwitiya","Tritiya"],["Punarvasu","Pushya"],["Taitila","Garija","Vanija"],["Brahma","Indra","Vaidhruthi"],"Pausa","Agrahayana",2083,1948,"Shishir","Friday"),
"2027-01-19": (["Ekadashi","Dwadashi","Trayodashi"],["Rohini","Mrigashirsha"],["Vishti","Bava","Balava","Kaulava"],["Brahma","Indra"],"Pausa","Pausa",2083,1948,"Shishir","Tuesday"),
"2027-03-22": (["Purnima","Pratipada"],["Uttara Phalguni","Hasta"],["Bava","Balava","Kaulava"],["Ganda","Vridhi"],"Phalguna","Phalguna",2083,1948,"Vasant","Monday"),
"2027-04-30": (["Navami","Dashami"],["Dhanishta","Shatabhisha"],["Garija","Vanija"],["Sukla","Brahma"],"Vaisakha","Chaitra",2084,1949,"Grishma","Friday"),
"2027-07-13": (["Dashami","Ekadashi"],["Vishaka","Anuradha"],["Garija","Vanija","Vishti"],["Sadhya","Subha"],"Ashadha","Ashadha",2084,1949,"Varsha","Tuesday"),
"2027-08-24": (["Saptami","Ashtami"],["Bharani","Krithika"],["Vishti","Bava","Balava"],["Dhruva","Vyaghata"],"Bhadrapada","Sravana",2084,1949,"Sharad","Tuesday"),
"2027-11-18": (["Panchami","Shashthi"],["Punarvasu","Pushya"],["Kaulava","Taitila","Garija"],["Sadhya","Subha","Sukla"],"Agrahayana","Kartika",2084,1949,"Hemant","Thursday"),
"2027-12-12": (["Chaturdashi","Purnima"],["Krithika","Rohini"],["Garija","Vanija","Vishti"],["Siddha","Sadhya"],"Agrahayana","Agrahayana",2084,1949,"Hemant","Sunday"),
}
# Prokerala spelling -> engine spelling
SPELL = {"shashthi": "shashti", "krithika": "krittika", "jyeshta": "jyeshtha", "moola": "mula", "dhrithi": "dhriti",
         "vaidhruthi": "vaidhriti", "vridhi": "vriddhi", "sukla": "shukla", "siva": "shiva", "soola": "shula",
         "sravana": "shravana", "vaisakha": "vaishakha", "pausa": "pausha", "vishaka": "vishakha",
         "garija": "garaja", "subha": "shubha", "sukarman": "sukarma", "variyan": "variyana",
         "vasant": "vasanta", "sharad": "sharada", "hemant": "hemanta", "shishir": "shishira",
         # naming variants of the SAME month / karana (engine -> Prokerala spelling)
         "margashirsha": "agrahayana", "gara": "garaja"}


def norm(s):
    s = s.lower().strip()
    return SPELL.get(s, s)


def same(a, b):
    a, b = norm(a), norm(b)
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def main():
    conv = next((x for x in sys.argv[1:] if not x.startswith("-")), "drik-v1")
    a = AstronomyAdapter(convention=conv)
    tot = {"ok": 0, "bad": 0}
    badlines = []
    for ds, (sr, ss, mr, ms, ti, na, ka, yo) in D.items():
        d = date.fromisoformat(ds)
        r = compute_daily(a, UJJAIN, d)
        nt, nn, nk, ny, purn, am, vs, sh, ritu, wd = N[ds]
        L = lambda x: datetime.fromisoformat(x).astimezone(IST)
        sunrise = L(r["sun"]["sunrise"]["atUtc"])
        lines, state = [], {"ok": True}

        def chk(label, good, detail=""):
            tot["ok" if good else "bad"] += 1
            if not good:
                state["ok"] = False
                badlines.append(f"{ds} {label} {detail}")
            lines.append(f"    {'OK ' if good else 'BAD'} {label} {detail}")

        chk("weekday", r["vara"]["name"] == wd, f"engine={r['vara']['name']} ref={wd}")
        m = r["masa"]
        chk("amanta month", same(m["amanta"]["name"], am), f"engine={m['amanta']['name']} ref={am}")
        chk("purnimanta month", same(m["purnimanta"]["name"], purn), f"engine={m['purnimanta']['name']} ref={purn}")
        chk("vikram samvat", m["samvat"]["vikramChaitradi"] == vs, f"engine={m['samvat']['vikramChaitradi']} ref={vs}")
        chk("shaka", m["samvat"]["shaka"] == sh, f"engine={m['samvat']['shaka']} ref={sh}")
        chk("ritu", same(r["season"]["drikRitu"], ritu), f"engine(drikRitu)={r['season']['drikRitu']} ref={ritu}")
        for kind, names, ends in (("tithi", nt, ti), ("nakshatra", nn, na), ("karana", nk, ka), ("yoga", ny, yo)):
            ivs = r[kind]["intervals"]
            ref_ends = []
            for s in ends:
                t = dt(d.year, s)
                if int(s[:2]) == 1 and d.month == 12:
                    t = t.replace(year=d.year + 1)
                ref_ends.append(t)
            ref_at_sr = next((n for n, t in zip(names, ref_ends) if t > sunrise), names[-1])
            eng = r[kind]["atSunrise"]["name"]
            chk(f"{kind} at sunrise", same(eng, ref_at_sr), f"engine={eng} ref={ref_at_sr}")
            for n, t in zip(names, ref_ends):
                near = min(ivs, key=lambda s: abs((L(s["endsAtUtc"]) - t).total_seconds()))
                diff = (L(near["endsAtUtc"]) - t).total_seconds()
                chk(f"{kind} {n} ends {t:%m-%d %H:%M}", abs(diff) <= 120 and same(near["name"], n),
                    f"engine {L(near['endsAtUtc']):%m-%d %H:%M:%S} ({near['name']}) diff={diff:+.0f}s")
        eng_sr = (sunrise - dt(d.year, f"{d:%m-%d} {sr}")).total_seconds()
        lines.append(f"    --  sunrise engine {sunrise:%H:%M:%S} vs Prokerala {sr} ({eng_sr:+.0f}s, info only)")
        print(f"{ds} {r['vara']['name'][:3]}  {'ALL OK' if state['ok'] else 'HAS DIFFERENCES'}")
        if "-v" in sys.argv or not state["ok"]:
            print("\n".join(lines))
    print(f"\nconvention {conv}: {tot['ok']} checks OK, {tot['bad']} BAD over {len(D)} days")
    print("\n".join(badlines))


if __name__ == "__main__":
    main()
