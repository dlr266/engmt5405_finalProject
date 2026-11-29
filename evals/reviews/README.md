# Review evaluation artifacts

Owner: Xinrui Xu. Generated from the local implementation for team review.

- `live_run/demo_runs.json`: twenty saved review-agent results, including one no-review case.
- `live_run/predictions.csv`: 912 selected comments, 906 classified and six unresolved. Review IDs are strings. These predictions are not human ground truth.
- `live_run/usage.json`: new metered calls for the full run, reusing smoke-test cache entries.
- `live_run/integration_summary.json`: independent validation of 331 complaint quotations and complaint counts, and graph replay for every demo listing. Other agents may still be placeholders.
- `cost_audit.json`: all locally metered costs in the session, plus an explicit unknown cost for 11 pre-fix responses.
- `human_evaluation/`: comparison of the frozen predictions with 199 final AI-assisted reviewed references after recorded joint decisions; one period-only comment is excluded. Fifty reviews have two reviewers. Final reference provenance is recorded in `data/labels/consensus_manifest.json`. These are AI-assisted reference agreement metrics, not independent accuracy.

Run `uv run python -m evals.score_reviews --labels <shared-sheet-export.csv>` after actual human review. Resolve missing predictions and incomplete annotations before claiming a score. The script rejects duplicate keys, altered source text, rounded IDs and unreviewed AI drafts marked Complete. It reports AI-assisted reference provenance; the resulting comparison is not an independent accuracy test.

See `docs/reviews_handoff.md` for commands, the shared sheet link, interpretation and limits.

## Consensus evaluation update

Run `uv run python -m evals.finalize_review_labels`, then `uv run python -m evals.score_reviews --labels data/labels/review_labels_consensus.csv`. Both original reviewer files and the six recorded joint decisions are retained separately. Finalization rejects missing or stale agreement, changed source text, missing reviewers and unsupported quotations. `human_evaluation/summary.md` explains the recalculated metrics; `inter_reviewer_agreement.json` retains agreement before discussion; `first_reviewer_evaluation/` preserves the earlier comparison. No report or slide changes are part of this update.

## Bounded quote recovery (November 21)

See `recovery_evaluation/README.md` for the measured #31 candidate change: 906/912 to 908/912 classified, with strict quote validation retained. The canonical 199-reference F1 is unchanged. `uv run python -m evals.review_recovery` reproduces the actual recorded correction responses without an API key; it writes separate outputs and does not overwrite the original evaluation.
