"""Astronomy adapter: the ONLY module that talks to the ephemeris library.

Backed by Skyfield (MIT) + JPL DE440s ephemeris (public domain).
No Swiss Ephemeris / AGPL code is used.

Times are passed around as (base_datetime_utc, offsets_in_seconds) so that
root-finding can evaluate many instants in one vectorised call.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from skyfield.api import Loader, wgs84
from skyfield.nutationlib import iau2000b_radians

from .ayanamsha import lahiri_mean_ayanamsha_deg

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
EPHEMERIS_FILE = "de440s.bsp"  # JPL DE440 short: 1849-2150


class EphemerisMissingError(RuntimeError):
    pass


@dataclass(frozen=True)
class AyanamshaConfig:
    name: str = "lahiri"
    # Swiss-Ephemeris-style default: ayanamsha includes nutation in longitude.
    include_nutation: bool = True


# Calculation conventions.  "drik-v1" is the DEFAULT; "astronomical" is the plain definition.
# "drik-v1" is an EMPIRICAL fit to 11 Drik Panchang city-days / 43 Tithi-Karana-Yoga-Nakshatra
# end times (validation/fit_*.py; all within the one-minute display window after the fit):
#   ayanamsha = mean Lahiri + 24.4" (no nutation; matches Drik's printed ayanamsha to <0.1"),
#   Moon longitude +20" relative to the apparent position, Sun unchanged,
#   Moon rise/set when the topocentric Moon CENTRE crosses the geometric horizon (0 deg),
#   Moon events listed for the sunrise -> next sunrise window.
# Sampled only from 2025-2030 / 6 cities: re-verify before relying on it elsewhere.
CONVENTIONS = {
    "astronomical": {"nutation": True, "ayan_arcsec": 0.0, "sun_arcsec": 0.0, "moon_arcsec": 0.0,
                     "moon_horizon": (-34.0 / 60.0, 0.25), "moon_window": "civil_day"},
    "drik-v1": {"nutation": False, "ayan_arcsec": 24.4, "sun_arcsec": 0.0, "moon_arcsec": -20.0,
                "moon_horizon": (0.0, 0.0), "moon_window": "sunrise_to_sunrise"},
}


# Bump a convention's version whenever any of its parameters above change.
CONVENTION_VERSIONS = {"astronomical": "1", "drik-v1": "1"}


class AstronomyAdapter:
    def __init__(self, data_dir: Path | str | None = None,
                 ayanamsha: AyanamshaConfig | None = None,
                 convention: str = "drik-v1"):
        if convention not in CONVENTIONS:
            raise ValueError(f"unknown convention {convention!r}")
        self.convention = convention
        self._conv = CONVENTIONS[convention]
        self.data_dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR
        self.ayanamsha = ayanamsha or AyanamshaConfig()
        if self.ayanamsha.name != "lahiri":
            raise ValueError("Only 'lahiri' ayanamsha is implemented")

        path = self.data_dir / EPHEMERIS_FILE
        if not path.exists():
            raise EphemerisMissingError(
                f"{path} not found. Run scripts/fetch_ephemeris.py first."
            )
        load = Loader(str(self.data_dir), verbose=False)
        self.ts = load.timescale()
        self.eph = load(EPHEMERIS_FILE)
        self._earth = self.eph["earth"]
        self._sun = self.eph["sun"]
        self._moon = self.eph["moon"]

    # ---- identity (stored with every result) -------------------------
    def identity(self) -> dict:
        """Everything about the astronomy setup that influences results."""
        if getattr(self, "_ephemeris_sha256", None) is None:
            h = hashlib.sha256()
            with open(self.data_dir / EPHEMERIS_FILE, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            self._ephemeris_sha256 = h.hexdigest()
        return {"convention": self.convention,
                "conventionVersion": CONVENTION_VERSIONS[self.convention],
                "conventionParameters": {k: (list(v) if isinstance(v, tuple) else v)
                                         for k, v in self._conv.items()},
                "ephemerisSha256": self._ephemeris_sha256}

    # ---- time helpers -------------------------------------------------
    def make_time(self, base: datetime, offsets_s=0.0):
        """Skyfield Time for base (aware UTC datetime) + offsets (seconds)."""
        if base.tzinfo is None:
            raise ValueError("base datetime must be timezone-aware")
        b = base.astimezone(timezone.utc)
        sec = b.second + b.microsecond / 1e6 + np.asarray(offsets_s, dtype=float)
        return self.ts.utc(b.year, b.month, b.day, b.hour, b.minute, sec)

    # ---- positions ----------------------------------------------------
    def _tropical_true_lon_deg(self, body, t):
        app = self._earth.at(t).observe(body).apparent()
        _, lon, _ = app.ecliptic_latlon(epoch="date")
        return lon.degrees

    def ayanamsha_deg(self, t):
        """Ayanamsha (degrees) to subtract from true tropical longitudes."""
        ayan = lahiri_mean_ayanamsha_deg(t.tt)
        if self.ayanamsha.include_nutation and self._conv["nutation"]:
            dpsi_rad, _ = iau2000b_radians(t)
            ayan = ayan + np.degrees(dpsi_rad)
        return ayan + self._conv["ayan_arcsec"] / 3600.0

    def ayanamsha_label(self) -> str:
        """Human-readable ayanamsha definition for the active convention."""
        c = self._conv
        parts = ["Lahiri mean"]
        if self.ayanamsha.include_nutation and c["nutation"]:
            parts.append("+ nutation")
        if c["ayan_arcsec"]:
            parts.append(f"{c['ayan_arcsec']:+.1f}\"")
        return f"{' '.join(parts)} ({self.convention})"

    def sidereal_longitudes(self, base: datetime, offsets_s=0.0):
        """(sun, moon) sidereal longitudes in degrees [0, 360)."""
        t = self.make_time(base, offsets_s)
        ayan = self.ayanamsha_deg(t)
        sun = (self._tropical_true_lon_deg(self._sun, t) - ayan - self._conv["sun_arcsec"] / 3600.0) % 360.0
        moon = (self._tropical_true_lon_deg(self._moon, t) - ayan - self._conv["moon_arcsec"] / 3600.0) % 360.0
        return sun, moon

    def sidereal_planetary_positions(self, instant_utc: datetime) -> dict:
        """Nine geocentric sidereal graha longitudes and daily motion.

        Uses the SAME convention as Panchang (self._conv, default drik-v1): the same ayanamsha_deg()
        for every graha and the same Sun/Moon offsets as sidereal_longitudes(), so a Rashifal Moon
        sign/Nakshatra can never disagree with the Panchang Moon at the same instant.
        Positions are geocentric apparent, ecliptic of date. Rahu/Ketu are MEAN lunar nodes
        (Meeus polynomial); speed is degrees per day (24 h central difference).
        """
        if instant_utc.tzinfo is None:
            raise ValueError("instant_utc must be timezone-aware")

        instant = instant_utc.astimezone(timezone.utc)
        body_candidates = {
            "sun": ("sun",),
            "moon": ("moon",),
            "mars": ("mars", "mars barycenter"),
            "mercury": ("mercury",),
            "jupiter": ("jupiter barycenter", "jupiter"),
            "venus": ("venus",),
            "saturn": ("saturn barycenter", "saturn"),
        }
        bodies = {}
        for graha, candidates in body_candidates.items():
            for candidate in candidates:
                try:
                    bodies[graha] = self.eph[candidate]
                    break
                except KeyError:
                    continue
            if graha not in bodies:
                raise RuntimeError(
                    f"DE440s does not contain a supported ephemeris target for {graha}"
                )

        def calculate(at: datetime) -> dict:
            t = self.make_time(at)
            ayan = float(self.ayanamsha_deg(t))
            graha_offset_deg = {"sun": self._conv["sun_arcsec"] / 3600.0,
                                "moon": self._conv["moon_arcsec"] / 3600.0}
            result = {}
            for graha, body in bodies.items():
                apparent = self._earth.at(t).observe(body).apparent()
                _, longitude, _ = apparent.ecliptic_latlon(epoch="date")
                result[graha] = (float(longitude.degrees) - ayan - graha_offset_deg.get(graha, 0.0)) % 360.0

            # Meeus mean longitude of the ascending lunar node (tropical),
            # converted to sidereal with the same ayanamsha as the other grahas.
            jd = float(np.asarray(t.tt))
            centuries = (jd - 2451545.0) / 36525.0
            omega = (125.04452 - 1934.136261 * centuries
                     + 0.0020708 * centuries**2 + centuries**3 / 450000.0) % 360.0
            rahu = (omega - ayan) % 360.0
            result["rahu"] = rahu
            result["ketu"] = (rahu + 180.0) % 360.0
            return result

        before = calculate(instant - timedelta(hours=12))
        current = calculate(instant)
        after = calculate(instant + timedelta(hours=12))
        positions = {}
        for graha, longitude in current.items():
            delta = (after[graha] - before[graha] + 180.0) % 360.0 - 180.0
            speed = delta  # 24-hour span, therefore degrees/day
            positions[graha] = {
                "longitude": round(longitude, 8),
                "speed": round(speed, 8),
                "retrograde": speed < 0.0,
            }
        ident = self.identity()
        t_ref = self.make_time(instant)
        return {
            "positions": positions,
            "ayanamsha": self.ayanamsha_label(),
            "ayanamshaDegrees": round(float(self.ayanamsha_deg(t_ref)), 8),
            "convention": ident["convention"],
            "conventionVersion": ident["conventionVersion"],
            "nodeMethod": "mean",
            "referenceTime": instant.isoformat(),
        }

    # ---- rise / set ---------------------------------------------------
    def rise_set(self, body_name: str, lat: float, lon: float,
                 start_utc: datetime, end_utc: datetime, elevation_m: float = 0.0):
        """Return [(datetime_utc, 'rise'|'set'), ...] in [start, end).

        Sun: upper limb, standard 34' refraction (horizon -0.8333 deg total).
        Moon: upper limb (radius 0.25 deg), standard refraction, topocentric.
        """
        from skyfield import almanac

        body = {"sun": self._sun, "moon": self._moon}[body_name]
        if body_name == "sun":
            horizon, radius = -34.0 / 60.0, 0.2666
        else:
            horizon, radius = self._conv["moon_horizon"]
        topos = wgs84.latlon(lat, lon, elevation_m=elevation_m)
        f = almanac.risings_and_settings(
            self.eph, body, topos, horizon_degrees=horizon,
            radius_degrees=radius,
        )
        t0 = self.ts.from_datetime(start_utc)
        t1 = self.ts.from_datetime(end_utc)
        times, kinds = almanac.find_discrete(t0, t1, f, epsilon=0.5 / 86400)
        out = []
        for t, k in zip(times, kinds):
            out.append((t.utc_datetime(), "rise" if int(k) == 1 else "set"))
        return out
