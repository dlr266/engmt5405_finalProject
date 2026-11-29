# Review module handoff

Owner: Xinrui Xu. This is a local implementation prepared for review; it has not been merged.

## Files and interface

`src/agents/reviews.py` provides `run(state) -> agent result`. It follows `docs/contracts.md`, reads the current data source through `load_tables()` and reads only the `[reviews]` settings. It does not mutate shared state or change the graph.

The agent selects the most recent distinct nonempty comments, capped at 50 per listing. Claude assigns the configured complaint and sentiment labels. Python validates response IDs, allowed labels and exact supporting quotes, then counts distinct review IDs and ranks recurring categories. The recommendation references its supporting evidence claim; each category evidence source contains `review_ids` and `review_quotes`.

Classification-derived counts use `kind="modeled"`. The raw available-review count is observed. This distinction matters: the shared checker can verify source IDs and numeric shape, but it does not prove that a semantic complaint label is correct. Human validation is still required. Returned flags and high uncertainty make this limitation visible.

## Run and score

```sh
# Install locked dependencies; tests are always offline.
uv sync --frozen
AIRBNB360_LLM_MODE=fake uv run pytest -q

# Requires the private local .env key. No key belongs in a commit.
AIRBNB360_LLM_MODE=live uv run python -m evals.run_reviews

# Rebuild the initial unlabeled sample. Do not overwrite ongoing shared human labels.
uv run python -m evals.prepare_review_labels --output-dir .cache/rebuilt_labels

# Export the Review labels tab as CSV after actual human review.
uv run python -m evals.score_reviews --labels path/to/human_export.csv
```

Saved runs and predictions are under `evals/reviews/live_run/`. Score output is under `evals/reviews/human_evaluation/`. The current AI-assisted drafts are in `data/labels/review_labels_ai_assisted.csv`; their provenance is recorded in `ai_labeling_manifest.json`. Raw prompts, API cache and the usage CSV remain local in `.cache/`.

## Shared human labeling sheet

https://docs.google.com/spreadsheets/d/10FXpOrEIV_t2lzxGFoaUxH_RwMqgs7H-Z1SNGEiJKUo/edit

All five teammates have editor access. The guide defines an AI-assisted workflow with user-confirmed human review complete. Xinrui Xu reviewed all 200 rows: slots 1–100 on 2026-11-19 and slots 101–200 on 2026-11-20. 199 rows are included and slot 189 is excluded as no usable text. The original assignment and phase columns remain scheduling context, not attribution of label authorship. Source data, sampling and AI-labeling manifests are in `data/labels/`.

Each row retains AI_label_source and records Reviewed, Xinrui Xu and the user-specified review date. Completion and dates were recorded from Xinrui’s confirmation. The 199 included rows are scored against the original saved model predictions; two original predictions abstained. Category F1 agreement ranges from 0.9091 to 1.0000. These are comparisons with AI-assisted reviewed references, not independent ground truth.

## Shared helper change requiring David review

The live smoke run exposed `AttributeError: ThinkingBlock has no attribute text` in `src/common/llm.py`. A local minimal compatibility patch adds the optional `disable_thinking` argument, selects only text response blocks, separates cache keys for that option, and records received-response usage before parsing. Reviews pass `disable_thinking=True` to fit structured answers within the shared output budget. Other callers keep the previous default behavior and cache keys.

Three offline regression tests cover thinking before text, metering responses with no text, and cache separation. This shared-file change is explicitly proposed for David's approval before merge. No shared schema or other member's agent has been edited.

## Limits and pending work

- Precision, recall and F1 against the 199 reviewed references are recorded in evals/reviews/human_evaluation/. AI-assisted references are not independent ground truth. Running the agent successfully is not a measure of classification accuracy.
- Exact quote checks catch invented quotations, not all semantic mistakes. Suspicious instruction-like comments are held for human review, and other malicious text may still evade detection.
- Nonempty review selection can miss complaints in older comments. The validation sample is balanced across the available demo listings, not representative of all Chicago properties.
- No-review listings produce no inferred improvement. Unsupported or unresolved comments stay unclassified and are flagged.
- The first pre-fix smoke attempt and diagnostic received 11 responses whose token usage was not recorded by the original helper. Their monetary cost is unknown. Later metered estimates must not be presented as the entire account bill.
- David approval and merge, integration feedback, final deck assembly, live rehearsal and Canvas submission remain external steps.

## Latest-main compatibility check

The review branch now includes main commit `4c4537d`. Both documentation conflicts were resolved by retaining every main row and appending Xinrui’s rows at the end, without blank lines inside either table. The merged branch passes 135 offline tests. A separate 20-listing sample-data replay used the unchanged saved real review outputs with the current market, pricing, investment, checker and strategy code; other LLM calls stayed offline. All 20 returned a plan, had no checker FAIL, held items, invalid sources or contract errors, and met the dashboard eligibility predicate before user acknowledgment. This is compatibility evidence, not a new full-data/live evaluation or user approval. Results: `evals/reviews/main_sync_validation.json`.
