"""Download the raw Inside Airbnb files listed in data/manifest.json and check them.

Run from the top folder of the repository:

    uv run python -m src.data_pipeline.download

The manifest is the list of what to download. For each file it holds the address (url) and,
once the file has been downloaded, its checksum (sha256), size (bytes), and download date.

- A file that is already on disk with the right checksum is not downloaded again.
- A new file with no checksum yet gets its checksum written into the manifest.
- A file whose checksum differs from the manifest stops the run. That means the source changed.

Raw files go to data/raw/<snapshot_id>/. That folder is never committed to git.
"""
import hashlib
import json
import shutil
import urllib.request
from datetime import datetime, timezone

from src.common.config import REPO_ROOT

MANIFEST_FILE = REPO_ROOT / "data" / "manifest.json"
RAW_FOLDER = REPO_ROOT / "data" / "raw"


def load_manifest(manifest_file=MANIFEST_FILE):
    """Read the manifest and return it as a dictionary."""
    return json.loads(manifest_file.read_text(encoding="utf-8"))


def save_manifest(manifest, manifest_file=MANIFEST_FILE):
    """Write the manifest back to disk, indented so changes are easy to read in git."""
    manifest_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def sha256_of_file(path):
    """Return the SHA-256 checksum of a file. Two files with the same checksum are identical."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while True:
            chunk = file.read(1024 * 1024)  # read 1 MB at a time, so large files do not fill the memory
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def fetch(url, path):
    """Download one address to one file on disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")  # write to a temporary name first
    with urllib.request.urlopen(url) as response, open(partial, "wb") as file:
        shutil.copyfileobj(response, file)
    partial.replace(path)  # rename only after the whole file arrived, so a broken download leaves no file


def get_file(entry, folder):
    """Make sure one manifest file is on disk and matches its checksum. Return its path.

    entry is one item from a snapshot's "files" list. This function may fill in its
    sha256, bytes, and downloaded_utc fields when the file is new.
    """
    path = folder / entry["name"]
    expected = entry.get("sha256")  # None when the file has never been downloaded before

    # Already on disk and identical to what the manifest recorded: nothing to do.
    if path.exists() and expected and sha256_of_file(path) == expected:
        return path

    fetch(entry["url"], path)
    actual = sha256_of_file(path)

    if expected and actual != expected:
        raise ValueError(
            "Checksum mismatch for %s. The manifest expects %s but the download gave %s. "
            "The source file has changed. Do not continue until the team agrees to update the manifest."
            % (entry["name"], expected, actual)
        )

    if not expected:
        # First download of this file: record what we got.
        entry["sha256"] = actual
        entry["bytes"] = path.stat().st_size
        entry["downloaded_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return path


def download_all(manifest_file=MANIFEST_FILE, raw_folder=RAW_FOLDER):
    """Download every file in the manifest. Return the manifest (with any new checksums filled in)."""
    manifest = load_manifest(manifest_file)
    for snapshot in manifest["snapshots"]:
        folder = raw_folder / snapshot["snapshot_id"]
        for entry in snapshot["files"]:
            path = get_file(entry, folder)
            print("ok  %s  %s" % (snapshot["snapshot_id"], path.name))
    save_manifest(manifest, manifest_file)
    return manifest


if __name__ == "__main__":
    download_all()
