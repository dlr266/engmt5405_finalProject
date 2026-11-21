"""Compare actually reviewed references with saved model predictions. Owner: Xinrui Xu."""
import argparse
import csv
import json
from pathlib import Path

from src.common.config import REPO_ROOT, load_settings


def read_rows(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def key(row):
    return row["snapshot_id"],row["listing_id"],row["review_id"]


def index_rows(rows, name):
    result={}
    for row in rows:
        k=key(row)
        if k in result:
            raise ValueError("Duplicate %s source key: %s" % (name,k))
        result[k]=row
    return result


def score(labels, predictions, categories, sentiments):
    """Missing labels never become zero. Missing predictions never silently disappear."""
    index_rows(labels,"label")
    predicted=index_rows(predictions,"prediction")
    complete=[x for x in labels if x.get("status")=="Complete"]
    counts={c:{"tp":0,"fp":0,"fn":0,"tn":0,"abstained_positive":0,"abstained_negative":0} for c in categories}
    correct_sentiment=0; abstained=0
    for row in complete:
        if row.get("AI_label_source") and (row.get("human_review_status")!="Reviewed"
                or not row.get("human_reviewer","").strip() or not row.get("reviewed_at","").strip()):
            raise ValueError("AI-assisted row has not recorded completed human review: "+row["review_id"])
        if not all(row.get(k,"").strip() for k in ("snapshot_id","listing_id","review_id","comments")):
            raise ValueError("Completed row has missing source fields")
        if row.get("sentiment") not in sentiments or any(row.get(c) not in ("0","1") for c in categories):
            raise ValueError("Completed row has missing or invalid labels: "+row["review_id"])
        if any(row[c]=="1" for c in categories) and not row.get("complaint_evidence","").strip():
            raise ValueError("Completed complaint row has no supporting evidence: "+row["review_id"])
        model=predicted.get(key(row))
        if model is None:
            raise ValueError("Missing or unresolved prediction for a completed human row: "+row["review_id"])
        if model.get("prediction_status")=="unresolved":
            # An explicit abstention is not a negative label. Count missed positives for recall,
            # disclose both abstention classes, and never credit an absent label as a true negative.
            abstained+=1
            for c in categories:
                if row[c]=="1":
                    counts[c]["fn"]+=1
                    counts[c]["abstained_positive"]+=1
                else:
                    counts[c]["abstained_negative"]+=1
            continue
        if model.get("prediction_status")!="classified":
            raise ValueError("Unknown saved prediction status")
        if model.get("sentiment") not in sentiments or any(model.get(c) not in ("0","1") for c in categories):
            raise ValueError("Saved prediction has invalid or missing labels")
        correct_sentiment+=int(row["sentiment"]==model["sentiment"])
        for c in categories:
            truth,pred=int(row[c]),int(model[c])
            label="tp" if truth and pred else "fn" if truth else "fp" if pred else "tn"
            counts[c][label]+=1
    metrics=[]
    for category,c in counts.items():
        tp,fp,fn,tn=(c[x] for x in ["tp","fp","fn","tn"])
        # Undefined metrics stay null: absence of positives is not evidence of perfect quality.
        precision=tp/(tp+fp) if tp+fp else None
        recall=tp/(tp+fn) if tp+fn else None
        f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
        metrics.append({"category":category,**c,"support":tp+fn,"n":len(complete),
                        "precision":precision,"recall":recall,"f1":f1})
    assisted=any(x.get("AI_label_source") for x in labels)
    result = {"status":"scored" if complete else "awaiting_human_review" if assisted else "awaiting_human_labels",
            "reference_label_method":"AI-assisted, human-reviewed" if assisted and complete else "AI-assisted, human review pending" if assisted else "Human labels",
            "interpretation":"Agreement with the reviewed reference labels. AI-assisted references are not independent ground truth." if assisted else "Comparison against supplied human labels.", "n_total":len(labels),
            "n_complete":len(complete),"n_excluded":sum(x.get("status")=="Exclude" for x in labels),
            "n_reviewed":sum(x.get("human_review_status")=="Reviewed" for x in labels),
            "n_pending":sum(x.get("status") not in ("Complete","Exclude") for x in labels),
            "n_needs_discussion":sum(x.get("status")=="Needs discussion" for x in labels),
            "n_not_complete":len(labels)-len(complete),"metrics":metrics,
            "model_abstentions":abstained,
            "classification_coverage":(len(complete)-abstained)/len(complete) if complete else None,
            "sentiment_accuracy":correct_sentiment/len(complete) if complete else None,
            "note":"Only completed, recorded human reviews are scored. Explicit model abstentions count as missed positive complaints and incorrect sentiment, never as confirmed negative labels. Null means undefined or not yet measured."}
    if any("reviewer_count" in row for row in labels):
        result.update(
            reference_stage="Final references after recorded joint decisions",
            n_double_reviewed=sum(row.get("reviewer_count") == "2" for row in labels),
            n_single_reviewed=sum(row.get("reviewer_count") == "1" for row in labels),
            n_joint_consensus_reviews=sum(row.get("reference_stage") == "Joint consensus" for row in labels),
        )
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels",required=True,help="Export the shared human sheet as CSV")
    parser.add_argument("--predictions",default=str(REPO_ROOT/"evals/reviews/live_run/predictions.csv"))
    parser.add_argument("--output-dir",default=str(REPO_ROOT/"evals/reviews/human_evaluation"))
    args=parser.parse_args(argv)
    labels,predictions=read_rows(args.labels),read_rows(args.predictions)
    # Catch spreadsheet ID rounding or source edits before evaluating a join.
    with (REPO_ROOT/"data/sample/reviews.csv").open(newline="",encoding="utf-8") as f:
        originals={(r["listing_id"],r["review_id"]):r["comments"] for r in csv.DictReader(f)}
    snapshot=load_settings()["data"]["snapshot_id"]
    for row in labels:
        original=originals.get((row["listing_id"],row["review_id"]))
        if row["snapshot_id"]!=snapshot or original is None or original!=row["comments"]:
            raise ValueError("Human sheet source IDs, snapshot or comment changed: "+row["review_id"])
    config=load_settings()["reviews"]
    result=score(labels,predictions,config["categories"],config["sentiments"])
    folder=Path(args.output_dir);folder.mkdir(parents=True,exist_ok=True)
    (folder/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    fields=["category","tp","fp","fn","tn","abstained_positive","abstained_negative","support","n","precision","recall","f1"]
    with (folder/"per_category.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(result["metrics"])
    print(json.dumps({k:v for k,v in result.items() if k!="metrics"},indent=2))
    return result


if __name__=="__main__":
    main()
