# Evaluation changelog

Record each change made in response to testing, feedback, or an observed failure.
Give the measure before and after, so the effect is clear.

| Date | Owner | What we saw | What we changed | Measure before | Measure after |
|---|---|---|---|---|---|
| 2026-11-15 | David Reeves | The public data has no price for each night. The 2026 price is a quote for one sampled stay. | Pricing design changed: base price from the quote, a weekend adjustment estimated from listings quoted on different dates, and a hand-collected check. | Not applicable | Not applicable |
| 2026-11-19 | Narain | Backtest (train 2026-06-24, test 2026-09-19, 4,724 listings): gradient boosting beat ridge on every measure. | Pricing model_type changed from ridge to gradient_boosting in config/decisions.toml. | Ridge MAE $107.02, RMSE $294.69, 80% range coverage 79.1% | Gradient boosting MAE $98.00, RMSE $283.90, range coverage 80.4% |
| 2026-11-20 | Xinrui Xu | Live review smoke run could not read ThinkingBlock as text. | Proposed shared-helper patch reads text blocks, optionally disables thinking for classification, separates cache options and meters usage before parsing. Rejected batch items are retried individually. | First demo listing: 0 of 50 selected comments classified; 11 early responses across smoke and diagnostic had no usage record. | Same listing: 50 of 50 classified. Full run: 906 of 912 comments classified across 20 listings. 331 complaint citations and counts checked with no failures. Human F1 remains pending. |

| 2026-11-20 | Xinrui Xu | User requested AI-assisted draft labels followed by actual human review. | Added per-row AI source, pending human review status, actual reviewer/date fields and a scoring gate that rejects unreviewed AI drafts marked Complete. Updated guide, report, slides and outgoing previews. | 200 unlabeled source rows; review workflow not yet recorded. | 199 AI drafts and one uninterpretable comment for discussion; all 200 human reviews Pending; no F1 claimed. |

| 2026-11-20 | Xinrui Xu | Xinrui explicitly confirmed review of all 200 rows and specified dates and exclusion. | Recorded Xinrui Xu and Reviewed on every row; slots 1–100 dated 2026-11-19, slots 101–200 dated 2026-11-20. Slot 189 is excluded for no usable content. Scored the 199 included AI-assisted reviewed references. | Human review Pending and no reference comparison reported. | User-confirmed review recorded for 200 rows, 199 included and 1 excluded. Category F1 agreement 0.9091–1.0000; provenance retained. |

The reviews entry is a measured local improvement before team integration, not completion of the later failure-list task #31. The shared helper patch requires David review. New `[reviews]` settings make sampling, batching, thresholds and cost estimates reproducible. Price assumptions and source are in the settings file and `evals/reviews/cost_audit.json`.
