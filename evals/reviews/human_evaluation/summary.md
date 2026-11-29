# Review reference evaluation after recorded consensus

The reference set contains 200 source reviews: 199 included and one period-only comment excluded. Fifty reviews have two recorded AI-assisted human reviews. Xinrui and Kezia confirmed six differing judgments across five reviews; the final reference applies those decisions. The other 150 records have one human reviewer, including the excluded record.

Frozen model predictions are unchanged. No new model or API calls were made for this evaluation.

## Model comparison

| Category | Support | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| cleanliness | 6 | 5 | 0 | 1 | 1.0000 | 0.8333 | 0.9091 |
| noise | 6 | 5 | 0 | 1 | 1.0000 | 0.8333 | 0.9091 |
| check-in | 4 | 4 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| accuracy | 6 | 6 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| amenities and maintenance | 21 | 20 | 1 | 1 | 0.9524 | 0.9524 | 0.9524 |
| host communication | 5 | 5 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| location and safety | 9 | 9 | 1 | 0 | 0.9000 | 1.0000 | 0.9474 |
| value | 5 | 5 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |

Sentiment agreement: 195/199 (97.99%). Classification coverage: 197/199 (98.99%). Two saved model predictions abstained; they count as incorrect sentiment and missed positive complaints, with no true-negative credit.

## Agreement before discussion

On the 50 overlapping reviews, sentiment matched in 47/50 (94%), complaint labels matched in 397/400 (99.25%), and all nine labels matched on 45/50 (90%). These pre-discussion values are retained after reconciliation.

## Provenance and limitations

Both reference streams are AI-assisted and human-reviewed. The first references largely reuse the evaluated model drafts. Double review and consensus improve traceability but do not establish independent accuracy. These numbers compare frozen predictions with the recorded reviewed references. On November 24, 2026, David Reeves accepted this AI-assisted, human-reviewed method for the final validation set, with the limitation above stated wherever the numbers are reported. Issue #41 is closed on that basis. The one excluded row, a comment that is only a period, stays excluded.

Original first-review labels: `data/labels/review_labels_ai_assisted.csv`. Original second-review labels: `data/labels/review_labels_kezia.csv`. Recorded decisions: `data/labels/review_consensus.csv`. Final reference: `data/labels/review_labels_consensus.csv`. Manifest: `data/labels/consensus_manifest.json`. The first-review-only score is retained under `first_reviewer_evaluation/`.

## Reproduce

```sh
uv run python -m evals.finalize_review_labels
uv run python -m evals.score_reviews --labels data/labels/review_labels_consensus.csv
```
