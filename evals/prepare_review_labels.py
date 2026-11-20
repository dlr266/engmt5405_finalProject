"""Build the reproducible, unlabeled human validation sample. Owner: Xinrui Xu."""
import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

from src.common.config import REPO_ROOT, load_settings

MEMBERS = ["David Reeves", "Jiwon Park", "Narain", "Xinrui Xu", "Kezia Mally Puteri", "Ziling Yan"]


def prepare(output_dir=None):
    settings = load_settings()
    source = REPO_ROOT / "data/sample/reviews.csv"
    with source.open(encoding="utf-8", newline="") as f:
        reviews = list(csv.DictReader(f))
    groups = {}
    seen = set()
    for review in reviews:
        # Review IDs stay strings: their precision would be lost in spreadsheet numbers.
        key = review["review_id"]
        if key in seen or not review["comments"].strip():
            continue
        seen.add(key)
        groups.setdefault(review["listing_id"], []).append(review)
    rng = random.Random(settings["reviews"]["label_sample_seed"])
    for group in groups.values():
        rng.shuffle(group)
    selected = []
    # Round-robin sampling spreads the validation set across listings with reviews.
    while len(selected) < settings["reviews"]["label_sample_size"]:
        added = False
        for listing_id in sorted(groups, key=int):
            if groups[listing_id] and len(selected) < settings["reviews"]["label_sample_size"]:
                selected.append(groups[listing_id].pop())
                added = True
        if not added:
            raise ValueError("Not enough distinct, nonempty reviews for the requested sample")
    cats = settings["reviews"]["categories"]
    header = ["slot", "assigned_to", "phase", "snapshot_id", "listing_id", "review_id", "date", "comments",
              "sentiment", *cats, "complaint_evidence", "status", "notes"]
    rows = []
    first_round = len(MEMBERS) * settings["reviews"]["presentation_reviews_per_member"]
    for i, review in enumerate(selected):
        # The first round gives each person a contiguous block of 17 reviews.
        owner = MEMBERS[i // settings["reviews"]["presentation_reviews_per_member"]] if i < first_round else MEMBERS[(i-first_round) % len(MEMBERS)]
        rows.append(dict(zip(header, [i+1, owner, "Presentation" if i < first_round else "Final",
                    settings["data"]["snapshot_id"], review["listing_id"], review["review_id"], review["date"],
                    review["comments"], "", *([""]*len(cats)), "", "Not started", ""])))
    folder = Path(output_dir) if output_dir else REPO_ROOT / "data/labels"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "review_labels.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header); writer.writeheader(); writer.writerows(rows)
    manifest = {"snapshot_id": settings["data"]["snapshot_id"], "source": "data/sample/reviews.csv",
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "seed": settings["reviews"]["label_sample_seed"],
                "sampling": "Shuffle within each listing, then round-robin across listings; no sentiment filtering",
                "sample_size": len(rows), "listing_count": len({x["listing_id"] for x in rows}),
                "presentation_count": first_round, "assignments": "Proposed; team may reassign rows without changing review IDs",
                "label_status": "Unlabeled human validation set. No AI-generated ground truth.",
                "review_ids": [x["review_id"] for x in rows]}
    (folder / "review_sample_manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir")
    args = parser.parse_args()
    rows = prepare(args.output_dir)
    print("Prepared %d unlabeled real reviews across %d listings." % (len(rows), len({x["listing_id"] for x in rows})))
