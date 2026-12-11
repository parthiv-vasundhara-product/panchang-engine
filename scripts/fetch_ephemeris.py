"""Download JPL DE440s (about 32 MB, public domain) into ./data."""
from pathlib import Path

from skyfield.api import Loader

data_dir = Path(__file__).resolve().parents[1] / "data"
data_dir.mkdir(exist_ok=True)
load = Loader(str(data_dir))
load("de440s.bsp")
print("Ephemeris ready in", data_dir)
