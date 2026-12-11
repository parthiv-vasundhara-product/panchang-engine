"""Seed location catalogue.

COORDINATES ARE APPROXIMATE CITY-CENTRE VALUES. Replace them with a reviewed
catalogue before production (spec section 5.1).  GeoJSON order is [lon, lat].
"""
from __future__ import annotations

from datetime import datetime, timezone

from .domain.daily_panchang import Location

_SEED = [
    ("ahmedabad", "Ahmedabad", "Gujarat", 23.0225, 72.5714),
    ("dwarka", "Dwarka", "Gujarat", 22.2394, 68.9678),
    ("somnath", "Somnath", "Gujarat", 20.8880, 70.4013),
    ("mumbai", "Mumbai", "Maharashtra", 19.0760, 72.8777),
    ("delhi", "Delhi", "Delhi", 28.6139, 77.2090),
    ("varanasi", "Varanasi", "Uttar Pradesh", 25.3176, 82.9739),
    ("kolkata", "Kolkata", "West Bengal", 22.5726, 88.3639),
    ("chennai", "Chennai", "Tamil Nadu", 13.0827, 80.2707),
    ("bengaluru", "Bengaluru", "Karnataka", 12.9716, 77.5946),
    ("guwahati", "Guwahati", "Assam", 26.1445, 91.7362),
]


def seed_documents(now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    docs = []
    for slug, name, state, lat, lon in _SEED:
        docs.append({
            "name": name, "slug": slug, "countryCode": "IN", "state": state,
            "coordinates": {"type": "Point", "coordinates": [lon, lat]},
            "latitude": lat, "longitude": lon,
            "timezone": "Asia/Kolkata", "isActive": True,
            "population": 0, "searchNames": sorted({name.lower(), slug}),
            "source": "seed-approximate-city-centre",
            "createdAt": now, "updatedAt": now,
        })
    return docs


def to_engine_location(doc: dict) -> Location:
    return Location(id=str(doc["_id"]), latitude=doc["latitude"],
                    longitude=doc["longitude"], timezone=doc["timezone"],
                    elevation_m=doc.get("elevationM", 0.0))
