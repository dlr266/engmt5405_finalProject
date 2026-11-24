# Guest Review Intelligence report section draft

Owner: Xinrui Xu. Prepared locally on November 20, 2026. Not yet approved or merged. The human evaluation numbers were updated on November 24, 2026 to match `evals/reviews/human_evaluation/summary.md`.

## Method

The review agent identifies recurring guest complaints and suggests improvements for a selected property. It reads the shared state and current data tables, selects up to 50 recent distinct nonempty comments, and uses the eight complaint categories and three sentiment tags in the team settings. Claude Haiku 5.5 classifies batches through the shared helper. Python validates the returned IDs, allowed labels and exact source quotes before counting distinct review IDs and ranking recurring categories.

Every recommendation references a category evidence item containing supporting review IDs and quotations. Classification-derived counts are modeled because they depend on interpretation. The available-review count is observed. Missing reviews produce no inferred property improvement. Unresolved predictions remain flagged and do not become negative examples.

## Measured local results

The live run processed all 20 demo listings and selected 912 comments. It classified 906 comments, with six unresolved. All saved agent results follow the shared contract. An independent check matched 331 complaint quotations to the original text and matched each category count to its distinct cited review IDs, with no failures. Graph replay returned a combined plan for every listing and held no review claims. Replay used existing caches and made no new metered API calls. Other unfinished agents still generate flags, so this is not final team integration approval.

The full offline project test suite passes 110 tests. Coverage includes invalid quotes and IDs, duplicate and missing classifications, no-review cases, snapshot mismatch, offline behavior, instruction-like input, score denominators and shared-helper compatibility.

## Human evaluation

A reproducible 200-review sample covers all 19 demo listings with comments. Xinrui Xu confirmed review of all 200 AI-assisted rows: the first 100 on November 19, 2026 and the second 100 on November 20, 2026. Slot 189 contains only a period and was excluded by Xinrui; 199 rows are included in the comparison. Reviewer, dates and exclusion are recorded from this user confirmation. The evaluation checks original text and exact IDs and preserves the AI-assisted reference method. Two original model predictions abstained; they count as missed positive complaints and incorrect sentiment rather than confirmed negative labels.

Kezia Mally Puteri then reviewed 50 of the rows a second time. The two reviews differed on six judgments across five reviews, and the final reference uses the decisions the two reviewers recorded together. The table compares the frozen model predictions with that final reference. The first-review-only values are kept in `evals/reviews/human_evaluation/first_reviewer_evaluation/`.

| Category | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| cleanliness | 6 | 1.0000 | 0.8333 | 0.9091 |
| noise | 6 | 1.0000 | 0.8333 | 0.9091 |
| check-in | 4 | 1.0000 | 1.0000 | 1.0000 |
| accuracy | 6 | 1.0000 | 1.0000 | 1.0000 |
| amenities and maintenance | 21 | 0.9524 | 0.9524 | 0.9524 |
| host communication | 5 | 1.0000 | 1.0000 | 1.0000 |
| location and safety | 9 | 0.9000 | 1.0000 | 0.9474 |
| value | 5 | 1.0000 | 1.0000 | 1.0000 |

The average F1 over the eight categories is 0.965. Sentiment agreement is 195/199 (97.99%). Original model classification coverage is 197/199 (98.99%). These high agreement values reflect AI-assisted references that largely reuse the model drafts, accepted after user-confirmed review. They do not establish independent accuracy.


## Improvement and cost

The original shared helper failed on ThinkingBlock responses, leaving the initial smoke listing with no classified comments. A proposed compatibility change selects text blocks, optionally disables thinking for classification, separates the cache key and records usage before parsing. After correction and individual retry of a rejected item, that listing classified all 50 selected comments. This is an execution-reliability improvement before the later team failure-list exercise.

The local session metered 197 responses, 175,180 input tokens and 56,500 output tokens. The estimated metered charge is $0.045768 using the standard Haiku 5.5 rates documented at https://platform.claude.com/docs/en/models/haiku-5-5/overview. Another 11 early received responses failed before the original helper recorded usage; their cost is unknown and excluded. This estimate is not the shared account bill.

## Responsible AI and limits

Guest reviews are untrusted text. The implementation separates model instructions from comments, holds obvious instruction-like text and validates exact quotations. These controls do not eliminate all prompt injection or semantic errors. The sample excludes reviewer identity fields and keeps source IDs for traceability. Guest statements are reports in a historical snapshot, not independently verified current defects. The validation sample is balanced by listing and cannot establish performance across all Chicago properties. Human labeling, David approval, final integration and host review remain necessary.

Sources: `evals/reviews/live_run/`, `evals/reviews/cost_audit.json`, `data/sample/README.md`, `docs/review_labeling_guide.md` and `docs/contracts.md`. AI assistance is recorded in `AI_USE.md`.
