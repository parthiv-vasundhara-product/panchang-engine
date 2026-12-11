"""Choghadiya (16 slots) and Hora (24 slots) vs Drik Panchang, Surat, 5 dates. Pages read through Chrome on 2026-12-09.
  .venv\\Scripts\\python validation\\compare_drik_choghadiya_hora.py
Every slot: name must match and its start time be within 90 s (Drik prints whole minutes). Tokens are
"<first two letters of name><hh:mm><A|P>" in Drik's order (day slots, then night slots)."""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
import compare_drik_cities as base
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import Location, compute_daily

CHO = {
"2026-01-14": "La07:19A Am08:41A Ka10:03A Sh11:25A Ro12:48P Ud02:10P Ch03:32P La04:55P Ud06:17P Sh07:55P Am09:32P Ch11:10P Ro12:48A Ka02:26A La04:03A Ud05:41A",
"2025-02-26": "La07:02A Am08:29A Ka09:57A Sh11:24A Ro12:52P Ud02:19P Ch03:47P La05:14P Ud06:42P Sh08:14P Am09:47P Ch11:19P Ro12:51A Ka02:24A La03:56A Ud05:28A",
"2025-07-29": "Ro06:11A Ud07:50A Ch09:28A La11:07A Am12:45P Ka02:24P Sh04:02P Ro05:40P Ka07:19P La08:41P Ud10:02P Sh11:24P Am12:45A Ch02:07A Ro03:28A Ka04:50A",
"2026-08-28": "Ch06:21A La07:56A Am09:30A Ka11:05A Sh12:40P Ro02:14P Ud03:49P Ch05:24P Ro06:58P Ka08:24P La09:49P Ud11:15P Sh12:40A Am02:05A Ch03:31A Ro04:56A",
"2027-03-22": "Am06:41A Ka08:12A Sh09:44A Ro11:15A Ud12:46P Ch02:17P La03:48P Am05:19P Ch06:50P Ro08:19P Ka09:48P La11:16P Ud12:45A Sh02:14A Am03:43A Ch05:12A",
}
HORA = {
"2026-01-14": "Me07:19A Mo08:13A Sa09:08A Ju10:03A Ma10:58A Su11:53A Ve12:48P Me01:43P Mo02:38P Sa03:32P Ju04:27P Ma05:22P Su06:17P Ve07:22P Me08:27P Mo09:32P Sa10:38P Ju11:43P Ma12:48A Su01:53A Ve02:58A Me04:03A Mo05:08A Sa06:13A",
"2025-02-26": "Me07:02A Mo08:00A Sa08:58A Ju09:57A Ma10:55A Su11:53A Ve12:52P Me01:50P Mo02:48P Sa03:47P Ju04:45P Ma05:43P Su06:42P Ve07:43P Me08:45P Mo09:47P Sa10:48P Ju11:50P Ma12:51A Su01:53A Ve02:54A Me03:56A Mo04:58A Sa05:59A",
"2025-07-29": "Ma06:11A Su07:17A Ve08:22A Me09:28A Mo10:34A Sa11:39A Ju12:45P Ma01:51P Su02:56P Ve04:02P Me05:08P Mo06:13P Sa07:19P Ju08:13P Ma09:08P Su10:02P Ve10:56P Me11:51P Mo12:45A Sa01:40A Ju02:34A Ma03:28A Su04:23A Ve05:17A",
"2026-08-28": "Ve06:21A Me07:24A Mo08:27A Sa09:30A Ju10:34A Ma11:37A Su12:40P Ve01:43P Me02:46P Mo03:49P Sa04:52P Ju05:55P Ma06:58P Su07:55P Ve08:52P Me09:49P Mo10:46P Sa11:43P Ju12:40A Ma01:37A Su02:34A Ve03:31A Me04:28A Mo05:24A",
"2027-03-22": "Mo06:41A Sa07:42A Ju08:43A Ma09:44A Su10:44A Ve11:45A Me12:46P Mo01:46P Sa02:47P Ju03:48P Ma04:49P Su05:49P Ve06:50P Me07:49P Mo08:49P Sa09:48P Ju10:47P Ma11:46P Su12:45A Ve01:44A Me02:44A Mo03:43A Sa04:42A Ju05:41A",
}


def parse(tok):
    name, h, m, ap = tok[:2], int(tok[2:4]), int(tok[5:7]), tok[7]
    return name, (h % 12 + (12 if ap == "P" else 0)) * 3600 + m * 60


def main():
    a = AstronomyAdapter()
    lat, lon = base.CITIES["surat"]
    ok = bad = 0
    for ds in CHO:
        r = compute_daily(a, Location(id="surat", latitude=lat, longitude=lon, timezone="Asia/Kolkata"), date.fromisoformat(ds))
        for kind, ref, key in (("choghadiya", CHO[ds], "name"), ("hora", HORA[ds], "planet")):
            eng = [t for t in r["timings"] if t["type"] == kind]
            eng.sort(key=lambda t: (t["period"] != "day", t["startsAtLocal"]))
            toks = [parse(x) for x in ref.split()]
            bads = []
            if len(eng) != len(toks):
                bads.append(f"count engine {len(eng)} vs Drik {len(toks)}")
            worst = 0
            for t, (nm, s) in zip(eng, toks):
                diff = base.wrap(base.sec(base.L(t["startsAtUtc"] if "startsAtUtc" in t else t["startsAtLocal"])) - s)
                worst = max(worst, abs(diff))
                if t[key][:2] != nm or abs(diff) > 90:
                    bads.append(f"{t[key]} {base.L(t['startsAtLocal']):%H:%M:%S} vs Drik {nm} ({diff:+.0f}s)")
            n_ok = len(toks) - len([b for b in bads if "count" not in b])
            ok += n_ok; bad += len(bads)
            print(f"{ds} {kind:10s} {'ALL OK' if not bads else 'DIFFERENCES'}  {len(toks)} slots, worst start diff {worst:.0f}s")
            for b in bads:
                print("    BAD", b)
    print(f"\n{ok} slots OK, {bad} BAD")


if __name__ == "__main__":
    main()
