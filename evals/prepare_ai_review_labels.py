"""Prepare traceable AI drafts for Xinrui to review. Never certify human review."""
import csv
import json
import argparse
from pathlib import Path

from src.common.config import REPO_ROOT, load_settings


# These are additional AI draft judgments, not human labels or changes to the original model evaluation.
AI_DRAFT_OVERRIDES = {
    "1682800796517284785": {"sentiment": "negative", "complaints": {
        "noise": "nonstop hammering, drilling",
        "amenities and maintenance": "There was also no hand soap in the bathroom"}},
    "1540716395131290065": {"sentiment": "positive", "complaints": {}},
}


def prepare(output_dir=None):
    config=load_settings()["reviews"]
    with (REPO_ROOT/"data/labels/review_labels.csv").open(newline="",encoding="utf-8") as f:
        source=list(csv.DictReader(f))
    with (REPO_ROOT/"evals/reviews/live_run/predictions.csv").open(newline="",encoding="utf-8") as f:
        predictions={r["review_id"]:r for r in csv.DictReader(f)}
    added=["AI_label_source","human_review_status","human_reviewer","reviewed_at"]
    headers=list(source[0])+added
    result=[]
    for original in source:
        row=dict(original); pred=predictions[row["review_id"]]
        row.update({"AI_label_source":"Claude Haiku 5.5", "human_review_status":"Pending",
                    "human_reviewer":"", "reviewed_at":"", "status":"AI draft - review pending",
                    "notes":"AI-assisted draft. Xinrui will review; no human review is recorded yet."})
        if pred["prediction_status"]=="classified":
            row["sentiment"]=pred["sentiment"]
            for c in config["categories"]:row[c]=pred[c]
            quotes=json.loads(pred["complaint_evidence"])
            row["complaint_evidence"]="; ".join(q["category"]+": "+q["quote"] for q in quotes)
        elif row["review_id"] in AI_DRAFT_OVERRIDES:
            draft=AI_DRAFT_OVERRIDES[row["review_id"]]
            row["AI_label_source"]="Codex GPT-6"
            row["sentiment"]=draft["sentiment"]
            for c in config["categories"]:row[c]=str(int(c in draft["complaints"]))
            row["complaint_evidence"]="; ".join(c+": "+q for c,q in draft["complaints"].items())
            assert all(q in row["comments"] for q in draft["complaints"].values())
        else:
            row["AI_label_source"]="No usable prediction"
            row["status"]="Needs discussion"
            row["notes"]="The source comment is only a period. No interpretable sentiment or complaint label is inferred. Human decision required."
        result.append(row)
    folder=Path(output_dir) if output_dir else REPO_ROOT/"data/labels"
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/"review_labels_ai_assisted.csv"
    if target.exists():
        with target.open(newline="",encoding="utf-8") as f:
            if any(r.get("human_review_status")=="Reviewed" for r in csv.DictReader(f)):
                raise ValueError("Refusing to overwrite reviewed labels; use a new output directory for draft regeneration")
    with target.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=headers,lineterminator="\n");w.writeheader();w.writerows(result)
    summary={"method":"AI-assisted labeling with human review", "human_review_status":"Pending",
             "rows":len(result),"ai_drafts":sum(r["status"]=="AI draft - review pending" for r in result),
             "needs_discussion":sum(r["status"]=="Needs discussion" for r in result),
             "human_reviewed":0,"reference_label_limit":"Reusing the agent's predictions as draft references is not independent ground truth. No accuracy results are reported before actual human review.",
             "original_assignments":"Proposed team review assignments retained for context, not claims of who authored labels.",
             "AI_draft_overrides":AI_DRAFT_OVERRIDES}
    (folder/"ai_labeling_manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
    return result,summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir")
    args=parser.parse_args()
    _,summary=prepare(args.output_dir);print(json.dumps(summary,indent=2))
