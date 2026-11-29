"""Compare frozen predictions with bounded repair; recorded responses by default.

Run python -m evals.review_recovery [--live] [--output-dir PATH].
The default uses committed actual response fixtures and needs no cache or API key.
--live replays all 20 listings, requiring the original local cache for the baseline,
and permits repair cache misses to call the shared helper. References are seen,
AI-assisted development references, so this is not a held-out accuracy test.
"""
import argparse
import csv
import json
from pathlib import Path
from unittest.mock import patch

from evals.run_reviews import usage_rows
from evals.score_reviews import read_rows, score
from src.agents import reviews
from src.common.config import REPO_ROOT, load_settings
from src.common.data import load_tables


def replay(settings):
    tables = load_tables("sample")
    predictions, citations, flags = [], 0, []
    for listing_id in tables["demo_listings"]["listing_id"]:
        records = reviews.select_reviews(tables["reviews"], listing_id, settings["max_reviews_per_listing"])
        valid, problems = reviews.classify_reviews(records, settings)
        if any(p.startswith("model_call_failed:") for p in problems):
            raise RuntimeError("Replay needs an uncached answer or the API failed; no result claimed. "
                               "Use --live explicitly to permit new API calls.")
        flags.extend({"listing_id": str(listing_id), "flag": p} for p in problems)
        classified = {r["review_id"]: r for r in valid}
        for original in records:
            item = classified.get(original["review_id"])
            complaints = item["complaints"] if item else []
            # Check every accepted quote independently of the model validator.
            assert all(c["quote"] and c["quote"] in original["text"] for c in complaints)
            citations += len(complaints)
            predictions.append({
                "listing_id": str(listing_id), "review_id": original["review_id"],
                "snapshot_id": load_settings()["data"]["snapshot_id"],
                "prediction_status": "classified" if item else "unresolved",
                "sentiment": item["sentiment"] if item else "",
                **{c: str(int(any(q["category"] == c for q in complaints))) if item else ""
                   for c in settings["categories"]},
                "complaint_evidence": json.dumps(complaints, ensure_ascii=False),
            })
    return predictions, citations, flags


def replay_recorded(settings):
    """Exercise actual validation/recovery with actual saved answers, without a model call."""
    predictions = read_rows(REPO_ROOT / "evals/reviews/live_run/predictions.csv")
    indexed = {(r["listing_id"], r["review_id"]): r for r in predictions}
    originals = load_tables("sample")["reviews"]
    cases = json.loads((REPO_ROOT / "evals/reviews/recovery_cases.json").read_text())["cases"]
    for case in cases:
        source = originals[originals["review_id"].astype(str) == case["review_id"]].iloc[0]
        records = [{"review_id": case["review_id"], "text": str(source["comments"])}]
        replies = iter([case["initial_reply"], case["repair_reply"]])
        def respond(prompt, **kwargs):
            payload = json.loads(prompt)
            assert (payload["reviews"] if isinstance(payload, dict) else payload) == records
            return next(replies)
        with patch.object(reviews, "get_mode", return_value="live"), patch.object(reviews, "ask_llm", respond):
            valid, _ = reviews.classify_reviews(records, settings)
        if valid:
            item = valid[0]; row = indexed[(case["listing_id"], case["review_id"])]
            row.update(prediction_status="classified", sentiment=item["sentiment"],
                       complaint_evidence=json.dumps(item["complaints"], ensure_ascii=False))
            row.update({c: str(int(any(q["category"] == c for q in item["complaints"])))
                        for c in settings["categories"]})
    citations = 0
    sources = {(str(r.listing_id), str(r.review_id)): str(r.comments) for r in originals.itertuples()}
    for row in predictions:
        for q in json.loads(row["complaint_evidence"]):
            assert q["quote"] and q["quote"] in sources[(row["listing_id"], row["review_id"])]
            citations += 1
    flags = [{"listing_id": r["listing_id"], "flag": "unresolved_review:" + r["review_id"]}
             for r in predictions if r["prediction_status"] == "unresolved"]
    return predictions, citations, flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "evals/reviews/recovery_evaluation")
    args = parser.parse_args()
    settings = load_settings()["reviews"]
    labels = read_rows(REPO_ROOT / "data/labels/review_labels_consensus.csv")
    folder = args.output_dir
    folder.mkdir(parents=True, exist_ok=True)
    summary = {"reference_method": "AI-assisted, human-reviewed; previously seen development references",
               "interpretation": "Targeted recovery on seen failures, not held-out accuracy or a new full integration run.",
               "baseline": "Replay current prompts with single_review_repair_attempts=0; frozen original predictions retained.",
               "scope": "20 sample demo listings; review classification only; no other agent calls.",
               "mode": "local cache plus live repair if needed" if args.live else "recorded real replies; no API calls"}
    start = len(usage_rows())
    for name, repairs in (("before", 0), ("after", 1)):
        if not args.live:
            predictions, citations, flags = replay_recorded({**settings, "single_review_repair_attempts": repairs})
        # Baseline must always replay the existing cached responses without spending.
        else:
            with patch.object(reviews, "get_mode", return_value="live"), patch("src.common.llm.get_mode", return_value="live"):
                if name == "before":
                    with patch("anthropic.Anthropic", side_effect=RuntimeError("cache-only replay")):
                        predictions, citations, flags = replay({**settings, "single_review_repair_attempts": repairs})
                else:
                    predictions, citations, flags = replay({**settings, "single_review_repair_attempts": repairs})
        evaluated = score(labels, predictions, settings["categories"], settings["sentiments"])
        original = read_rows(REPO_ROOT / "evals/reviews/live_run/predictions.csv")
        old = {(p["listing_id"], p["review_id"]): p for p in original}
        differences = [p["review_id"] for p in predictions if any(
            p[k] != old[(p["listing_id"], p["review_id"])][k]
            for k in ["prediction_status", "sentiment", *settings["categories"]])]
        with (folder / (name + "_changed_predictions.csv")).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(predictions[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(p for p in predictions if p["review_id"] in differences)
        summary[name] = {
            "selected": len(predictions), "classified": sum(p["prediction_status"] == "classified" for p in predictions),
            "validated_citations": citations, "flags": flags, "reference_evaluation": evaluated,
            "different_from_frozen_prediction_ids": differences,
        }
    fresh = usage_rows()[start:]
    inputs, outputs = sum(int(r[2]) for r in fresh), sum(int(r[3]) for r in fresh)
    summary["new_usage"] = {"api_calls": len(fresh), "input_tokens": inputs, "output_tokens": outputs,
                            "estimated_usd": (inputs * settings["input_usd_per_million_tokens"] +
                                              outputs * settings["output_usd_per_million_tokens"]) / 1e6,
                            "note": "Token estimate for this invocation, not an invoice; cache hits add no usage rows."}
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    for name in ("before", "after"):
        r = summary[name]; e = r["reference_evaluation"]
        f1 = sum(m["f1"] for m in e["metrics"]) / len(e["metrics"])
        print(name, "classified", r["classified"], "/", r["selected"], "macro F1", round(f1, 6),
              "sentiment", e["sentiment_accuracy"], "changed IDs", r["different_from_frozen_prediction_ids"])
    print("new_usage", summary["new_usage"])


if __name__ == "__main__":
    main()
