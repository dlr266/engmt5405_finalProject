# Review quote recovery — November 21, 2026

Owner: Xinrui Xu. Supports Xinrui's module change for #31; it does not close the shared issue.

## Failure triage

PR #63 reports 199 scored references with two abstentions. Replaying the frozen review prompts additionally exposes six unresolved records across the full 912-comment demo sample:

| Priority within reviews | Failure | Records before | Reason for priority |
|---|---|---:|---|
| 1 | Non-exact model quotes reject the entire review | 3 | Actionable source-format failure; one record accounts for the missed cleanliness/noise/amenities positives in the reviewed reference set |
| 2 | Explicit model abstentions | 3 | Preserve uncertainty rather than forcing a label; includes emoji-only and period-only text |

This is a review-module triage from the saved run, not Ziling's team-wide ranked failure list. At the time of this change, #28 and PR #63 are open and that team-wide list has not been committed. Dave/Ziling should confirm the selected item fits #31; the shared issue and Xinrui's checkbox are left open pending that coordination and review.

## Change and actual results

A rejected single-review reply receives at most one fresh correction prompt containing the original comment and the rejected answer as untrusted data. The same strict validator checks the correction. Exact review IDs, categories, case-sensitive quote substrings and explicit abstentions retain their existing safeguards. Invalid batch answers still fall back to individual reviews. No reference labels are supplied to the classifier.

| Measure | Before | After |
|---|---:|---:|
| Classified comments across 20 demo listings | 906 / 912 | 908 / 912 |
| Records rejected for non-exact quotes | 3 | 1 |
| Complaint category citations passing exact-source validation | 331 | 338 |
| Explicit abstentions | 3 | 3 |
| Macro complaint F1 against 199 reviewed references | 0.964741 | 0.964741 |
| Sentiment agreement against those references | 195 / 199 | 195 / 199 |
| Classified references in the 199-row score set | 197 / 199 | 197 / 199 |

Recovered IDs: `1298037637588350598`, `1758053934581029814`. They fall outside the 199 included references, so semantic accuracy for the recovered labels is not newly established and the reference F1 does not change. Record `1682800796517284785` still fails strict quote validation; it remains unresolved and still contributes missed positives in the reference comparison. The four remaining unresolved records are visible in the saved summary.

The initial generic correction attempt recovered 0 of 3 quote failures (`trial_1_summary.json`). Supplying the actual rejected answer recovered 2 of 3 (`live_summary.json`). Both attempts are disclosed: six new metered calls total, 5,557 input tokens and 1,323 output tokens; estimated additional cost $0.0012172 using the recorded project rates, not an invoice. Existing prompts used the local cache.

These are development results on previously seen data. The references are AI-assisted, human-reviewed; this is not independent or held-out accuracy. Frozen `live_run` predictions, reference labels and the canonical `human_evaluation` files remain unchanged.

## Reproduce and inspect

Run from the repository root:

```sh
uv run python -m evals.review_recovery
AIRBNB360_LLM_MODE=fake uv run pytest tests/test_reviews.py tests/test_review_recovery.py
```

The default uses actual saved model replies in `../recovery_cases.json` and makes no API calls. `summary.json` records this portable replay. `after_changed_predictions.csv` contains only the two changed predictions. `live_summary.json` is the actual live/cache replay result; `trial_1_summary.json` preserves the unsuccessful attempt.

`--live` reruns all 20 listings using the original local prompt cache for the baseline, and permits new correction calls if their cache entries are missing. It requires the project's configured API credentials for those new calls; no cache files or credentials are committed.

The regression suite also builds recovered review results and replays all 20 sample listings through the integrated graph with the other model calls offline. Every replay returns a strategy plan, with no runtime error, contract violation, checker FAIL or held item. This is a saved-review compatibility check, not a full-data live rerun or actual host approval.

## Post-presentation synchronization — November 24, 2026

Merged main `bada3fb` into `task-6-3-review-recovery` after the presentation, as Dave requested. Resolved the shared changelog conflict by retaining every main and review-branch row in one table. Main’s pricing, checker, adversarial-test and dashboard updates are retained.

Validation after synchronization: `AIRBNB360_LLM_MODE=fake uv run pytest -q` finished with 209 passed and 1 XPASS, no failures. The XPASS is an existing adversarial loan-term case on the merged main. The recorded recovery replay still gives 906/912 before and 908/912 after, with macro F1 0.964741 unchanged and zero new API calls. Original predictions, reviewed references and canonical evaluation files remain unchanged. PR #71 is left for Dave to review and merge.
