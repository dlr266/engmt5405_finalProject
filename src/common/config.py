"""Read the team settings file, config/decisions.toml."""
import tomllib
from pathlib import Path

# The top folder of the repository (two levels above this file's folder).
REPO_ROOT = Path(__file__).resolve().parents[2]
SETTINGS_FILE = REPO_ROOT / "config" / "decisions.toml"


def load_settings():
    """Return all settings as a dictionary, for example load_settings()["market"]["max_distance_km"]."""
    with open(SETTINGS_FILE, "rb") as file:
        return tomllib.load(file)
