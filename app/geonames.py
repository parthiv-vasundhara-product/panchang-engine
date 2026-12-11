"""GeoNames (https://www.geonames.org, CC BY 4.0) India places -> `locations` documents.

Pure functions, no database access: parsing, slug assignment and document building.
Data files (download.geonames.org/export/dump/): IN.txt (from IN.zip), admin1CodesASCII.txt, admin2Codes.txt.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# GeoNames feature codes kept: inhabited places.  Dropped: PPLQ (abandoned), PPLH (historical),
# PPLW (destroyed), PPLX (section of a place), PPLF (farm village), PPLR (religious community).
KEEP_FEATURE_CODES = {"PPL", "PPLA", "PPLA2", "PPLA3", "PPLA4", "PPLA5", "PPLC", "PPLG", "PPLL", "PPLS"}
SOURCE = "geonames"
MAX_ALT_NAMES = 12


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def read_names(path: Path, prefix: str = "IN.") -> dict[str, str]:
    """admin1CodesASCII.txt / admin2Codes.txt -> {'IN.09': 'Gujarat'} (the ASCII name column)."""
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if parts[0].startswith(prefix) and len(parts) >= 3:
            out[parts[0]] = parts[2] or parts[1]
    return out


def read_places(path: Path):
    """Yield GeoNames rows (list of 19 str) for kept inhabited places in India."""
    with path.open(encoding="utf-8", newline="") as fh:
        for r in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(r) >= 19 and r[8] == "IN" and r[6] == "P" and r[7] in KEEP_FEATURE_CODES:
                yield r


def _latin_alt_names(alternate: str, exclude: set[str]) -> list[str]:
    out: list[str] = []
    for n in alternate.split(","):
        n = n.strip()
        if not n or n.lower() in exclude or not n.isascii():
            continue
        out.append(n.lower())
        exclude.add(n.lower())
        if len(out) >= MAX_ALT_NAMES:
            break
    return out


def parse_row(r: list[str], admin1: dict[str, str], admin2: dict[str, str]) -> dict:
    a1, a2 = r[10], r[11]
    state = admin1.get(f"IN.{a1}")
    district = admin2.get(f"IN.{a1}.{a2}") if a2 else None
    ascii_name = r[2] or r[1]
    names = [ascii_name.lower()]
    search = list(dict.fromkeys(names + _latin_alt_names(r[3], set(names))))
    elevation = r[15] or r[16]
    return {
        "geonameId": int(r[0]), "name": r[1], "asciiName": ascii_name,
        "latitude": float(r[4]), "longitude": float(r[5]),
        "featureCode": r[7], "stateCode": a1, "state": state, "district": district,
        "population": int(r[14] or 0), "elevationM": float(elevation) if elevation not in ("", "-9999") else 0.0,
        # India uses one civil timezone; GeoNames tags a few disputed-region places Asia/Karachi.
        "timezone": "Asia/Kolkata", "searchNames": search,
    }


def assign_slugs(places: list[dict], existing: dict[int, str]) -> dict[int, str]:
    """Stable slugs.  Existing slugs (by geonameId) never change.  New places: the most populous place with a
    given name gets the plain slug ('ahmedabad'); others get '<name>-<state>', then '<name>-<state>-<district>',
    then '<name>-<geonameId>'.  Deterministic for the same input."""
    result = dict(existing)
    taken = set(existing.values())
    for p in sorted((p for p in places if p["geonameId"] not in existing),
                    key=lambda p: (-p["population"], p["geonameId"])):
        base = slugify(p["asciiName"]) or str(p["geonameId"])
        state = slugify(p["state"] or "")
        district = slugify(p["district"] or "")
        for cand in (base, f"{base}-{state}" if state else None,
                     f"{base}-{state}-{district}" if state and district else None,
                     f"{base}-{p['geonameId']}"):
            if cand and cand not in taken:
                result[p["geonameId"]] = cand
                taken.add(cand)
                break
    return result


def to_document(p: dict, slug: str, now: datetime | None = None) -> dict:
    """Fields written on every import ($set); `createdAt` and `slug` are insert-only (set by the repository)."""
    now = now or datetime.now(timezone.utc)
    return {
        "name": p["name"], "asciiName": p["asciiName"], "slug": slug, "countryCode": "IN",
        "state": p["state"], "stateCode": p["stateCode"], "district": p["district"],
        "coordinates": {"type": "Point", "coordinates": [p["longitude"], p["latitude"]]},
        "latitude": p["latitude"], "longitude": p["longitude"], "elevationM": p["elevationM"],
        "timezone": p["timezone"], "population": p["population"], "featureCode": p["featureCode"],
        "geonameId": p["geonameId"], "searchNames": sorted(set(p["searchNames"] + [slug])),
        "isActive": True, "source": SOURCE,
    }
