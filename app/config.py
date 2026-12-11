"""Settings from environment variables. No secrets in source control."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"   # next to app/, whatever the current folder

ENGINE_NAME = "panchang-engine"
ENGINE_VERSION = "1.2.0"  # 1.1.0: drik-v1 default; 1.2.0: sankranti audit trail, ritu/ayana basis labels
EPHEMERIS_NAME = "JPL DE440s"
DEFAULT_CONVENTION = "drik-v1"


def cache_version(convention: str, convention_version: str) -> str:
    """Cache identity includes both the engine and astronomy-convention versions.

    The format intentionally changes existing cache keys once so records created before
    convention-version tracking cannot be mistaken for records using the current convention.
    """
    if not convention or not convention_version:
        raise ValueError("convention and convention_version are required")
    return f"{ENGINE_VERSION}+{convention}@{convention_version}"


EPHEMERIS_RANGE = (date(1849, 12, 26), date(2150, 1, 22))  # hard limit of de440s.bsp


@dataclass(frozen=True)
class Settings:
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "panchang_engine"
    internal_token: str | None = None         # required unless allow_no_auth
    allow_no_auth: bool = False               # local development only
    supported_start: date = date(2020, 1, 1)  # range actually validated so far
    supported_end: date = date(2035, 12, 31)
    max_range_days: int = 366


def _date(env, name: str, default: date) -> date:
    v = env.get(name)
    return date.fromisoformat(v) if v else default


def load_dotenv(path: Path = ENV_FILE, env=os.environ) -> None:
    """Read KEY=VALUE lines from `.env` into the environment. Real environment variables win over the file."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip().removeprefix("export ").strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        env.setdefault(key, value)


def load_settings(env=os.environ) -> Settings:
    if env is os.environ:
        load_dotenv()
    d = Settings()
    return Settings(
        mongo_uri=env.get("MONGO_URI", d.mongo_uri),
        mongo_db=env.get("MONGO_DB", d.mongo_db),
        internal_token=env.get("INTERNAL_API_TOKEN") or None,
        allow_no_auth=env.get("ALLOW_NO_AUTH", "").lower() in ("1", "true", "yes"),
        supported_start=_date(env, "SUPPORTED_START", d.supported_start),
        supported_end=_date(env, "SUPPORTED_END", d.supported_end),
        max_range_days=int(env.get("MAX_RANGE_DAYS", d.max_range_days)),
    )
