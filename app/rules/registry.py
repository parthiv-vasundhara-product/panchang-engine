"""Load and validate versioned calendar profiles (data, not if/else)."""
from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

PROFILE_DIR = Path(__file__).resolve().parent / "profiles"
MONTH_SYSTEMS = {"amanta", "purnimanta"}
SAMVAT_PRIMARY = {"vikram_chaitradi", "vikram_kartikadi", "shaka"}


class ProfileError(ValueError):
    pass


@dataclass(frozen=True)
class Profile:
    id: str
    version: str
    display_name: str
    calculation_system: str
    ayanamsha: str
    ayanamsha_mode: str
    primary_month_system: str
    secondary_month_system: str
    day_assignment: str
    samvat_primary: str
    timezone_source: str

    def snapshot(self) -> dict:
        """Everything that influences the result, stored with each record."""
        return asdict(self)


def _parse(path: Path) -> Profile:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    try:
        p = Profile(
            id=raw["profile"]["id"], version=raw["profile"]["version"],
            display_name=raw["profile"]["display_name"],
            calculation_system=raw["astronomy"]["calculation_system"],
            ayanamsha=raw["astronomy"]["ayanamsha"],
            ayanamsha_mode=raw["astronomy"]["ayanamsha_mode"],
            primary_month_system=raw["calendar"]["primary_month_system"],
            secondary_month_system=raw["calendar"]["secondary_month_system"],
            day_assignment=raw["calendar"]["day_assignment"],
            samvat_primary=raw["calendar"]["samvat_primary"],
            timezone_source=raw["location"]["timezone_source"],
        )
    except KeyError as e:
        raise ProfileError(f"{path.name}: missing key {e}") from e
    # Fail closed on anything the engine cannot honour.
    if p.calculation_system != "drik":
        raise ProfileError(f"{p.id}: unsupported calculation_system {p.calculation_system!r}")
    if p.ayanamsha != "lahiri" or p.ayanamsha_mode != "sidereal":
        raise ProfileError(f"{p.id}: unsupported ayanamsha {p.ayanamsha!r}/{p.ayanamsha_mode!r}")
    if p.day_assignment != "local_sunrise":
        raise ProfileError(f"{p.id}: unsupported day_assignment {p.day_assignment!r}")
    if {p.primary_month_system, p.secondary_month_system} != MONTH_SYSTEMS:
        raise ProfileError(f"{p.id}: month systems must be amanta + purnimanta")
    if p.samvat_primary not in SAMVAT_PRIMARY:
        raise ProfileError(f"{p.id}: unknown samvat_primary {p.samvat_primary!r}")
    if p.timezone_source != "iana":
        raise ProfileError(f"{p.id}: timezone_source must be 'iana'")
    return p


def normalise_id(profile_id: str) -> str:
    return profile_id.strip().lower().replace("-", "_")


class ProfileRegistry:
    def __init__(self, directory: Path | str = PROFILE_DIR):
        self._profiles: dict[str, Profile] = {}
        for path in sorted(Path(directory).glob("*.toml")):
            p = _parse(path)
            if p.id in self._profiles:
                raise ProfileError(f"duplicate profile id {p.id}")
            self._profiles[p.id] = p
        if not self._profiles:
            raise ProfileError(f"no profiles found in {directory}")

    def get(self, profile_id: str, version: str | None = None) -> Profile:
        p = self._profiles.get(normalise_id(profile_id))
        if p is None or (version is not None and p.version != version):
            raise KeyError(profile_id)
        return p

    def all(self) -> list[Profile]:
        return list(self._profiles.values())
