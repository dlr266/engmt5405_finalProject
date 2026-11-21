"""Check saved evidence independently, then replay the graph. Owner: Xinrui Xu."""
import csv
import json
from pathlib import Path

from src.common.config import REPO_ROOT
from src.common.contracts import find_result_problems
from src.common.llm import USAGE_FILE
from src.graph.build_graph import run_listing


def main():
    folder=REPO_ROOT/"evals/reviews/live_run"
    runs=json.loads((folder/"demo_runs.json").read_text())
    with (REPO_ROOT/"data/sample/reviews.csv").open(newline="",encoding="utf-8") as f:
        originals={(row["listing_id"],row["review_id"]):row["comments"] for row in csv.DictReader(f)}
    failures=[];checked_quotes=0
    for row in runs:
        listing_id=str(row["listing_id"])
        for item in row["result"]["evidence"]:
            source=item["source"]
            ids=source.get("review_ids",[])
            if ids and any((listing_id,key) not in originals for key in ids):
                failures.append("unknown source review: "+item["claim_id"])
            if item["claim_id"].startswith("reviews.complaint_"):
                if item["value"]!=len(set(ids)):
                    failures.append("count mismatch: "+item["claim_id"])
                for quote in source["review_quotes"]:
                    checked_quotes+=1
                    if quote["quote"] not in originals.get((listing_id,quote["review_id"]),""):
                        failures.append("quote mismatch: "+quote["review_id"])
    before=len(USAGE_FILE.read_text().splitlines())
    graphs=[]
    for row in runs:
        state=run_listing(row["listing_id"])
        graphs.append({"listing_id":row["listing_id"],"errors":state["errors"],
                       "review_contract_errors":find_result_problems(state["reviews"]),
                       "checker_status":state["checker"]["status"],
                       "strategy_returned":state["strategy"] is not None,
                       "held_review_claims":[x for x in state["checker"]["held_items"] if x.startswith("reviews.")]})
    after=len(USAGE_FILE.read_text().splitlines())
    result={"listings":len(graphs),"checked_complaint_quotes":checked_quotes,"evidence_failures":failures,
            "new_metered_calls_during_graph_replay":after-before,"graph_results":graphs,
            "note":"Other unfinished agents still produce placeholder flags; this does not establish final team integration success."}
    (folder/"integration_summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="graph_results"},indent=2))
    if failures or any(x["errors"] or x["review_contract_errors"] or x["held_review_claims"] or not x["strategy_returned"] for x in graphs):
        raise SystemExit("Review integration checks failed; inspect saved summary")


if __name__=="__main__":
    main()
