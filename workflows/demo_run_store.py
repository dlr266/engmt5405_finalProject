"""Read/write graph results for all 20 demo listings, outside the repository."""
import json
import os
from pathlib import Path

from src.graph.run import to_plain


def saved_dir():
    return Path(os.getenv("AIRBNB360_SAVED_RUN_DIR", str(Path.home() / ".airbnb360" / "saved_runs")))


def save_demo_run(state, directory=None, source="sample"):
    directory = Path(directory) if directory else saved_dir()
    if source not in ("sample", "curated"):
        raise ValueError("Unknown data source")
    directory = directory / source
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (str(int(state["listing_id"])) + ".json")
    path.write_text(json.dumps(to_plain(state), indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_demo_run(listing_id, directory=None, source="sample"):
    directory = Path(directory) if directory else saved_dir()
    if source not in ("sample", "curated"):
        raise ValueError("Unknown data source")
    path = directory / source / (str(int(listing_id)) + ".json")
    if not path.exists():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    if int(result.get("listing_id", -1)) != int(listing_id):
        raise ValueError("Saved result is for a different listing")
    return result
