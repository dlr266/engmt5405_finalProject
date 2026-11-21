"""Build traceable final references from two reviews and recorded joint decisions."""
import argparse
import copy
import csv
import json
import re
from pathlib import Path

from src.common.config import REPO_ROOT, load_settings
from evals.score_reviews import index_rows, key, read_rows


def finalize(first, second, decisions, categories, sentiments):
    """Keep inputs unchanged; require a recorded decision for each differing label."""
    first_index = index_rows(first, "first reviewer")
    second_index = index_rows(second, "second reviewer")
    fields = ["sentiment", *categories]
    agreed = {}
    for decision in decisions:
        decision_key = (decision["review_id"], decision["field"])
        if decision_key in agreed:
            raise ValueError("Duplicate consensus decision")
        if (decision["discussion_status"] != "Agreed"
                or not decision["confirmed_by"].strip() or not decision["confirmed_at"].strip()
                or decision["agreed_final_label"] not in
                (sentiments if decision["field"] == "sentiment" else ["0", "1"])):
            raise ValueError("Consensus decision is not complete")
        agreed[decision_key] = decision
    if not set(second_index).issubset(first_index):
        raise ValueError("Second reviewer source not in first review")
    final, used = copy.deepcopy(first), set()
    agreement = {field: 0 for field in fields}
    complete_rows_match = 0
    changed = []
    source_fields = ["comments", "slot", "date"]
    for row in final:
        row.update(reviewer_count="1", reference_stage="Single reviewed",
                   first_reviewed_at=row["reviewed_at"], second_reviewed_at="", consensus_date="")
        other = second_index.get(key(row))
        if other is None:
            continue
        if any(row[field] != other[field] for field in source_fields):
            raise ValueError("Second reviewer source text or slot changed")
        if (other["status"] != "Complete" or not other["human_reviewer"].strip()
                or not other["reviewed_at"].strip()):
            raise ValueError("Second reviewer record is incomplete")
        if other["sentiment"] not in sentiments or any(other[c] not in ("0", "1") for c in categories):
            raise ValueError("Second reviewer labels are invalid")
        row_dates = []
        matches = 0
        for field in fields:
            equal = row[field] == other[field]
            agreement[field] += int(equal)
            matches += int(equal)
            if equal:
                continue
            decision_key = (row["review_id"], field)
            decision = agreed.get(decision_key)
            if decision is None:
                raise ValueError("Missing agreed decision for " + str(decision_key))
            if (decision["Xinrui_original"] != row[field]
                    or decision["Kezia_original"] != other[field]
                    or decision["slot"] != row["slot"]
                    or row["human_reviewer"] not in decision["confirmed_by"]
                    or other["human_reviewer"] not in decision["confirmed_by"]):
                raise ValueError("Consensus does not match original reviewer records")
            before = row[field]
            row[field] = decision["agreed_final_label"]
            row_dates.append(decision["confirmed_at"])
            used.add(decision_key)
            changed.append({"slot": row["slot"], "review_id": row["review_id"],
                            "field": field, "before": before, "final": row[field]})
        complete_rows_match += int(matches == len(fields))
        # These recorded decisions agree with the second review. Keep its evidence,
        # which includes every newly accepted complaint and omits rejected complaints.
        if any(row[field] != other[field] for field in fields):
            raise ValueError("Final label differs from second review; supply adjudicated evidence")
        row["complaint_evidence"] = other["complaint_evidence"]
        row["human_reviewer"] += "; " + other["human_reviewer"]
        row["reviewed_at"] = max(row["reviewed_at"], other["reviewed_at"], *row_dates)
        row.update(reviewer_count="2", reference_stage="Joint consensus" if row_dates else "Two reviews agree",
                   second_reviewed_at=other["reviewed_at"], consensus_date=max(row_dates) if row_dates else "")
        row["notes"] += " Second review: " + other["labeling_method"] + ". Original versions retained; final labels use recorded joint decisions."
    if set(agreed) != used:
        raise ValueError("Unused or stale consensus decision")
    for row in final:
        if row["status"] != "Complete":
            continue
        evidence = row.get("complaint_evidence", "")
        separator = r";\s*(?=(?:" + "|".join(map(re.escape, categories)) + r"):)|\n"
        quotes = [part.strip().partition(":") for part in re.split(separator, evidence) if part.strip()]
        covered = set()
        for category, colon, quote in quotes:
            category, quote = category.strip(), quote.strip()
            if not colon or category not in categories or row[category] != "1" or not quote or quote not in row["comments"]:
                raise ValueError("Final reference has an unsupported quote: " + row["review_id"])
            covered.add(category)
        if any(row[c] == "1" and c not in covered for c in categories):
            raise ValueError("Final reference complaint lacks a quote")
    n = len(second)
    summary = {"method": "AI-assisted, human-reviewed with recorded joint decisions",
               "n_total": len(final), "n_included": sum(r["status"] == "Complete" for r in final),
               "n_excluded": sum(r["status"] == "Exclude" for r in final),
               "n_double_reviewed": n, "n_single_reviewed": len(final) - n,
               "changed_judgments": changed, "n_changed_reviews": len({r["review_id"] for r in changed}),
               "pre_discussion_agreement": {"n": n, "matches_by_field": agreement,
                    "sentiment": agreement["sentiment"] / n if n else None,
                    "complaint_labels": sum(agreement[c] for c in categories) / (n * len(categories)) if n else None,
                    "all_labels": complete_rows_match / n if n else None},
               "interpretation": "Agreement between AI-assisted human-reviewed references. Neither inter-reviewer agreement nor model comparison establishes independent accuracy."}
    return final, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", default=str(REPO_ROOT / "data/labels/review_labels_ai_assisted.csv"))
    parser.add_argument("--second", default=str(REPO_ROOT / "data/labels/review_labels_kezia.csv"))
    parser.add_argument("--decisions", default=str(REPO_ROOT / "data/labels/review_consensus.csv"))
    parser.add_argument("--output-dir", default=str(REPO_ROOT / "data/labels"))
    args = parser.parse_args()
    config = load_settings()["reviews"]
    final, summary = finalize(read_rows(args.first), read_rows(args.second), read_rows(args.decisions),
                              config["categories"], config["sentiments"])
    folder = Path(args.output_dir); folder.mkdir(parents=True, exist_ok=True)
    with (folder / "review_labels_consensus.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(final[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(final)
    (folder / "consensus_manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "changed_judgments"}, indent=2))


if __name__ == "__main__":
    main()
