"""Save all demo review results, model predictions and metered usage. Owner: Xinrui Xu."""
import argparse
import csv
import json
from pathlib import Path

from src.agents.reviews import run, select_reviews, slug
from src.common.config import REPO_ROOT, load_settings
from src.common.contracts import find_result_problems
from src.common.data import load_tables
from src.common.llm import USAGE_FILE, get_mode
from src.common.state import new_state


def usage_rows():
    if not USAGE_FILE.exists():
        return []
    with USAGE_FILE.open(newline="") as f:
        return list(csv.reader(f))


def run_demo(output_dir, limit=None):
    folder = Path(output_dir); folder.mkdir(parents=True, exist_ok=True)
    tables, settings = load_tables(), load_settings()
    config = settings["reviews"]
    mode = get_mode()
    rows_before = len(usage_rows())
    ids = tables["demo_listings"]["listing_id"].tolist()
    if limit:
        ids = ids[:limit]
    all_runs, predictions, problems = [], [], []
    for index, listing_id in enumerate(ids):
        # Allow interrupted runs to resume without re-paying for cached prompts.
        state = new_state(int(listing_id), snapshot_id=settings["data"]["snapshot_id"])
        result = run(state)
        current_problems = find_result_problems(result)
        if current_problems:
            problems.append({"listing_id":int(listing_id),"problems":current_problems})
        all_runs.append({"listing_id": int(listing_id), "mode":mode,"result":result})
        evidence={item["claim_id"]:item for item in result["evidence"]}
        classified=evidence.get("reviews.classified",{}).get("source",{}).get("review_ids",[])
        selected=select_reviews(tables["reviews"],listing_id,config["max_reviews_per_listing"])
        for review in selected:
            review_id=review["review_id"]
            row={"listing_id":str(listing_id),"review_id":review_id,"snapshot_id":state["snapshot_id"],
                 "prediction_status":"classified" if review_id in classified else "unresolved","sentiment":""}
            for sentiment in config["sentiments"]:
                if review_id in evidence.get("reviews.sentiment_"+sentiment,{}).get("source",{}).get("review_ids",[]):
                    row["sentiment"]=sentiment
            quotes=[]
            for category in config["categories"]:
                item=evidence.get("reviews.complaint_"+slug(category),{})
                source=item.get("source",{})
                row[category]=str(int(review_id in source.get("review_ids",[]))) if review_id in classified else ""
                quotes.extend({"category":category,**q} for q in source.get("review_quotes",[]) if q["review_id"]==review_id)
            row["complaint_evidence"]=json.dumps(quotes,ensure_ascii=False)
            predictions.append(row)
        fresh=usage_rows()[rows_before:]
        # Only rows added during this invocation count toward new spend. Cache hits cost zero here.
        inputs=sum(int(x[2]) for x in fresh); outputs=sum(int(x[3]) for x in fresh)
        estimate=(inputs*config["input_usd_per_million_tokens"]+outputs*config["output_usd_per_million_tokens"])/1_000_000
        print("Listing %d/%d: %s; classified %s; new estimated USD %.6f" %
              (index+1,len(ids),listing_id,len(classified),estimate),flush=True)
        (folder/"demo_runs.json").write_text(json.dumps(all_runs,indent=2,ensure_ascii=False)+"\n")
        if estimate > config["live_run_budget_usd"]:
            raise RuntimeError("Review run budget reached; saved completed listings before stopping")
    fields=["listing_id","review_id","snapshot_id","prediction_status","sentiment",*config["categories"],"complaint_evidence"]
    with (folder/"predictions.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(predictions)
    fresh=usage_rows()[rows_before:]
    usage={"mode":mode,"model":settings["llm"]["model"],"listings_run":len(all_runs),
           "contract_errors":problems,"selected_reviews":len(predictions),
           "classified_reviews":sum(x["prediction_status"]=="classified" for x in predictions),
           "new_api_calls":len(fresh),"input_tokens":sum(int(x[2]) for x in fresh),
           "output_tokens":sum(int(x[3]) for x in fresh),"pricing_source":config["pricing_source"],
           "input_usd_per_million_tokens":config["input_usd_per_million_tokens"],
           "output_usd_per_million_tokens":config["output_usd_per_million_tokens"],
           "estimated_new_usd":estimate,"cost_note":"Token-based estimate for new uncached calls, not an invoice. Shared helper cache hits are not charged again.",
           "human_label_status":"Pending independent human annotation; no accuracy claim is made."}
    (folder/"usage.json").write_text(json.dumps(usage,indent=2)+"\n")
    print(json.dumps(usage,indent=2))
    return usage


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",default=str(REPO_ROOT/"evals/reviews/live_run"))
    parser.add_argument("--limit",type=int)
    args=parser.parse_args()
    run_demo(args.output_dir,args.limit)
