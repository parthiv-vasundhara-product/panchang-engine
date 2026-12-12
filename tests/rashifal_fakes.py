"""Shared fake adapters for the Rashifal unit and API tests (no ephemeris needed)."""
from datetime import datetime, timedelta, timezone

NINE = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu")
# One graha per sign region; Rahu/Ketu opposite.  Test fixture only.
DEFAULT_LONGITUDES = {"sun": 10.0, "moon": 250.0, "mars": 70.0, "mercury": 100.0, "jupiter": 130.0,
                      "venus": 160.0, "saturn": 190.0, "rahu": 220.0, "ketu": 40.0}


class FakeAdapter:
    """Static longitudes; optional linear motion (degrees per day) and a fixed 06:30 IST sunrise."""
    convention = "drik-v1"

    def __init__(self, longitudes=None, motion=None, sunrise_ist=(6, 30)):
        self.longitudes = dict(longitudes or DEFAULT_LONGITUDES)
        self.motion = motion or {}
        self.sunrise_ist = sunrise_ist
        self.rise_calls = 0

    def identity(self):
        """Same keys as AstronomyAdapter.identity(); the service stores them with every result."""
        return {"convention": self.convention, "conventionVersion": 1, "conventionParameters": {},
                "ephemerisSha256": "fake-adapter"}

    def _lon(self, graha, instant):
        ref = datetime(2026, 12, 11, tzinfo=timezone.utc)
        days = (instant.astimezone(timezone.utc) - ref).total_seconds() / 86400.0
        return (self.longitudes[graha] + self.motion.get(graha, 0.0) * days) % 360.0

    def sidereal_graha_longitude(self, graha, instant):
        return self._lon(graha, instant)

    def sidereal_graha_longitudes(self, instant):
        return {g: self._lon(g, instant) for g in NINE}

    def sidereal_planetary_positions(self, instant):
        pos = {}
        for g in NINE:
            speed = self.motion.get(g, -0.05 if g in ("rahu", "ketu") else 0.0)
            pos[g] = {"longitude": self._lon(g, instant), "speed": speed,
                      "retrograde": speed < 0}
        return {"referenceTime": instant.isoformat(), "ayanamsha": "Lahiri mean +24.4\" (test fixture)",
                "ayanamshaDegrees": 24.24, "convention": "drik-v1", "conventionVersion": "1",
                "nodeMethod": "mean", "positions": pos}

    def rise_set(self, body, lat, lon, start_utc, end_utc, elevation_m=0.0):
        self.rise_calls += 1
        out = []
        ist = timezone(timedelta(hours=5, minutes=30))
        d = start_utc.astimezone(ist).date()
        for off in (-1, 0, 1):
            r = datetime(d.year, d.month, d.day, *self.sunrise_ist, tzinfo=ist) + timedelta(days=off)
            if start_utc <= r < end_utc:
                out.append((r.astimezone(timezone.utc), "rise"))
        return out
