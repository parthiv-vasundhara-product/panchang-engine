"""Residual report: signed engine-minus-reference errors per metric and convention, written to validation/reports/.

  .venv\\Scripts\\python validation\\residuals.py

Neutral astronomical references (timeanddate.com; `astronomical` convention) are kept SEPARATE from the
Drik-compatibility comparison (`drik-v1`, see fit_drik_offsets.py), as the audit requires: a third-party display
time is not astronomical truth unless its convention is known.
"""
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
import compare_moon_events
import compare_moon_phases
import fit_drik_offsets
from app.astronomy.ephemeris import AstronomyAdapter


def _row(name, v):
    a = [abs(x) for x in v]
    return (f"{name:28s} n={len(v):3d} median={statistics.median(v):+6.1f}s  mean={statistics.mean(v):+6.1f}s  "
            f"min={min(v):+6.0f}s  max={max(v):+6.0f}s  max|e|={max(a):5.0f}s")


def main():
    astro = AstronomyAdapter(convention="astronomical")
    lines = ["# Residual report (engine - reference, seconds)", "",
             "Reference times are shown to the minute and truncated, so a correct engine value lies ~0..+60 s after them.", "",
             "## Neutral astronomical references - convention `astronomical`", "```"]
    ph = compare_moon_phases.run(astro)
    for k, v in ph.items():
        lines.append(_row(f"moon phase {k}", v))
    lines.append(_row("moon phase ALL", [x for v in ph.values() for x in v]))
    d, missing, extra = compare_moon_events.run(astro)
    lines.append(_row("moonrise Ahmedabad 2025-03", d["rise"]))
    lines.append(_row("moonset Ahmedabad 2025-03", d["set"]))
    lines += ["```", f"unmatched moon events: missing={len(missing)} extra={len(extra)}", "",
              "## Drik compatibility - convention `drik-v1` (calibration vs holdout)", "```"]
    rows = fit_drik_offsets.residuals(AstronomyAdapter())
    for part in ("calibration", "holdout"):
        lines.append(f"{part:12s} {fit_drik_offsets.stats(rows, part)}")
    for kind in ("tithi", "karana", "nakshatra", "yoga"):
        v = [r[4] for r in rows if r[3] == kind]
        lines.append(_row(f"drik {kind} end", v))
    lines.append("```")
    text = "\n".join(lines)
    print(text)
    (ROOT / "validation/reports/residuals.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
