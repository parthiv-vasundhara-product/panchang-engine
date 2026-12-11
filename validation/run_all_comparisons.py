"""Run every comparison in one go and print one summary table.

  .venv\\Scripts\\python validation\\run_all_comparisons.py

Each step is a separate script run in its own process; the last relevant output lines are shown.
Takes roughly 6-8 minutes."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

STEPS = [
    ("Drik Panchang (11 city-days, 2025-2030, 6 cities)", ["validation/compare_drik.py", "drik-v1"], 8),
    ("Drik Panchang, 5 new cities (Chrome-read pages): all page fields", ["validation/compare_drik_all.py"], 6),
    ("Drik Panchang: Choghadiya + Hora (Surat, 5 dates)", ["validation/compare_drik_choghadiya_hora.py"], 4),
    ("Prokerala: names, months, samvat, ritu, anga end times (22 days)", ["validation/compare_prokerala_full.py", "drik-v1"], 3),
    ("Prokerala: Rahu/Yama/Gulika/Abhijit/Brahma/Choghadiya (22 days)", ["validation/compare_prokerala_timings.py"], 10),
    ("Prokerala: Hora + Dur Muhurta", ["validation/compare_prokerala_hora_muhurta.py"], 5),
    ("timeanddate: moon phases + Ahmedabad moonrise (astronomical mode)", None, 0),
    ("Internal consistency + NOAA sunrise (every 3rd day 2025-2027)", ["validation/run_years.py", "drik-v1"], 2),
    ("Unit/API tests", ["-m", "pytest", "-q", "-p", "no:cacheprovider"], 3),
]


def run(args, tail):
    t0 = time.time()
    p = subprocess.run([PY, "-W", "ignore", *args], cwd=ROOT, capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode, out[-tail:] if tail else out, time.time() - t0


def main():
    rows = []
    for name, args, tail in STEPS:
        print(f"\n=== {name}", flush=True)
        if args is None:
            args = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_reference_checks.py"]
            tail = 3
        code, lines, dt = run(args, tail)
        print("\n".join("   " + l for l in lines))
        rows.append((name, code, dt))
    print("\n\nSUMMARY")
    for name, code, dt in rows:
        print(f"  {'PASS' if code == 0 else 'FAIL'}  {dt:5.0f}s  {name}")
    sys.exit(any(c for _, c, _ in rows))


if __name__ == "__main__":
    main()
