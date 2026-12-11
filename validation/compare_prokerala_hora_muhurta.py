"""Hora and Dur Muhurta vs Prokerala.

  .venv\\Scripts\\python validation\\compare_prokerala_hora_muhurta.py

HORA (Prokerala hora.php, Bikaner, 21 days): the page lists 24 horas.  From four printed times (end of day hora 1,
start of day hora 12, end of night hora 1, start of night hora 12) we recover sunrise, sunset and next sunrise,
check day and night agree on sunset (a non-circular test of the equal-division rule), then rebuild all 24 horas with
our rules and compare the planet order and those four times.
DUR MUHURTA (Prokerala Panchang pages, Ujjain, 21 days): our rule table fed with Prokerala's own sunrise/sunset/
next sunrise; each listed interval must match within 61 s.
Not implemented in the engine (so not compared): Varjyam, Amrit Kaal, Anandadi yoga, Chandrabalam/Tarabalam."""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from compare_prokerala import D, IST
from compare_prokerala_timings import T, hm
from app.timings.timings import compute_timings

LET = {"Sun": "u", "Moon": "o", "Mars": "r", "Mercury": "e", "Jupiter": "j", "Venus": "v", "Saturn": "t"}
# date: (planet order, end of day hora 1, start of day hora 12, end of night hora 1, start of night hora 12)
H = {
"2025-01-10": ("veotjruveotjruveotjruveo","08:25","17:03","19:03","06:25"),
"2025-02-26": ("eotjruveotjruveotjruveot","08:05","17:34","19:34","06:04"),
"2025-05-12": ("otjruveotjruveotjruveotj","06:59","18:06","20:06","04:58"),
"2025-06-25": ("eotjruveotjruveotjruveot","06:55","18:23","20:23","04:55"),
"2025-07-29": ("ruveotjruveotjruveotjruv","07:08","18:17","20:17","05:08"),
"2025-11-15": ("tjruveotjruveotjruveotjr","07:55","16:46","18:46","05:56"),
"2025-12-21": ("uveotjruveotjruveotjruve","08:19","16:50","18:50","06:19"),
"2026-01-14": ("eotjruveotjruveotjruveot","08:25","17:05","19:05","06:25"),
"2026-02-17": ("ruveotjruveotjruveotjruv","08:12","17:29","19:29","06:11"),
"2026-06-15": ("otjruveotjruveotjruveotj","06:53","18:21","20:21","04:52"),
"2026-07-20": ("otjruveotjruveotjruveotj","07:04","18:21","20:21","05:04"),
"2026-08-28": ("veotjruveotjruveotjruveo","07:20","17:55","19:55","05:20"),
"2026-11-12": ("jruveotjruveotjruveotjru","07:53","16:47","18:48","05:54"),
"2026-12-25": ("veotjruveotjruveotjruveo","08:20","16:52","18:52","06:21"),
"2027-01-19": ("ruveotjruveotjruveotjruv","08:25","17:09","19:09","06:25"),
"2027-03-22": ("otjruveotjruveotjruveotj","07:42","17:44","19:44","05:41"),
"2027-04-30": ("veotjruveotjruveotjruveo","07:07","18:00","20:00","05:06"),
"2027-07-13": ("ruveotjruveotjruveotjruv","07:01","18:23","20:23","05:01"),
"2027-08-24": ("ruveotjruveotjruveotjruv","07:19","17:58","19:59","05:19"),
"2027-11-18": ("jruveotjruveotjruveotjru","07:57","16:46","18:46","05:57"),
"2027-12-12": ("uveotjruveotjruveotjruve","08:13","16:46","18:46","06:14"),
}
# Dur Muhurat intervals as printed by Prokerala (Ujjain); 2027-12-12 was not captured.
DM = {
"2025-01-10": ["09:22-10:05", "12:55-13:38"], "2025-02-26": ["12:16-13:02"],
"2025-05-12": ["12:49-13:41", "15:26-16:18"], "2025-06-25": ["12:02-12:56"],
"2025-07-29": ["08:37-09:29", "23:28-00:11"], "2025-11-15": ["08:11-08:55"],
"2025-12-21": ["16:17-16:59"], "2026-01-14": ["12:14-12:57"],
"2026-02-17": ["09:17-10:02", "23:24-00:15"], "2026-06-15": ["12:54-13:47", "15:35-16:28"],
"2026-07-20": ["12:59-13:52", "15:38-16:31"], "2026-08-28": ["08:42-09:32", "12:53-13:43"],
"2026-11-12": ["10:21-11:05", "14:44-15:27"], "2026-12-25": ["09:16-09:58", "12:47-13:30"],
"2027-01-19": ["09:23-10:06", "23:17-00:10"], "2027-03-22": ["12:57-13:45", "15:22-16:10"],
"2027-04-30": ["08:32-09:24", "12:49-13:41"], "2027-07-13": ["08:33-09:26", "23:28-00:11"],
"2027-08-24": ["08:41-09:32", "23:21-00:06"], "2027-11-18": ["10:23-11:06", "14:43-15:27"],
}


def at(d: date, s: str, after: datetime | None = None) -> datetime:
    h, m = map(int, s.split(":"))
    t = datetime(d.year, d.month, d.day, h, m, tzinfo=IST)
    while after is not None and t < after:
        t += timedelta(days=1)
    return t


def hora_test():
    ok = bad = 0
    msgs = []
    for ds, (seq, h1e, h12s, n1e, n12s) in H.items():
        d = date.fromisoformat(ds)
        a1, a12 = at(d, h1e), at(d, h12s)
        x = (a12 - a1) / 10
        sr = a1 - x
        ss = sr + 12 * x
        b1 = at(d, n1e, a12); b12 = at(d, n12s, b1)
        y = (b12 - b1) / 10
        ss2 = b1 - y
        nsr = ss2 + 12 * y
        checks = []
        checks.append(("day/night agree on sunset", abs((ss - ss2).total_seconds()) <= 90, f"{(ss - ss2).total_seconds():+.0f}s"))
        items = [i for i in compute_timings(d.weekday(), sr, ss2, nsr) if i["type"] == "hora"]
        eng = "".join(LET[i["planet"]] for i in items)
        checks.append(("planet order (24)", eng == seq, f"engine {eng} vs {seq}"))
        pts = [("day hora 1 end", items[0]["endsAt"], a1), ("day hora 12 start", items[11]["startsAt"], a12),
               ("night hora 1 end", items[12]["endsAt"], b1), ("night hora 12 start", items[23]["startsAt"], b12)]
        for n, e, p in pts:
            checks.append((n, abs((e - p).total_seconds()) <= 61, f"{(e - p).total_seconds():+.0f}s"))
        for n, g, det in checks:
            ok += g; bad += (not g)
            if not g: msgs.append(f"{ds} {n}: {det}")
    return ok, bad, msgs


def dur_test():
    ok = bad = 0
    msgs = []
    for ds, ivs in DM.items():
        d = date.fromisoformat(ds)
        sr, ss = at(d, D[ds][0]), at(d, D[ds][1])
        nsr = at(d + timedelta(days=1), T[ds][5])
        items = [i for i in compute_timings(d.weekday(), sr, ss, nsr) if i["type"] == "dur_muhurta"]
        good_n = len(items) == len(ivs)
        ok += good_n; bad += (not good_n)
        if not good_n: msgs.append(f"{ds}: engine has {len(items)} Dur Muhurta, Prokerala {len(ivs)}")
        for it in sorted(items, key=lambda i: i["startsAt"]):
            best = min(ivs, key=lambda iv: abs((at(d, iv.split("-")[0], sr - timedelta(hours=1)) - it["startsAt"]).total_seconds()))
            s0, e0 = best.split("-")
            ps = at(d, s0, sr - timedelta(hours=1))
            pe = at(d, e0, ps)
            g = abs((it["startsAt"] - ps).total_seconds()) <= 61 and abs((it["endsAt"] - pe).total_seconds()) <= 61
            ok += g; bad += (not g)
            if not g: msgs.append(f"{ds} dur muhurta #{it['muhurta']} {it['period']}: engine {it['startsAt']:%H:%M:%S}-{it['endsAt']:%H:%M:%S} vs {best}")
    return ok, bad, msgs


if __name__ == "__main__":
    for name, fn in (("HORA", hora_test), ("DUR MUHURTA", dur_test)):
        ok, bad, msgs = fn()
        print(f"{name}: {ok} checks OK, {bad} BAD")
        print("\n".join("  " + m for m in msgs))
