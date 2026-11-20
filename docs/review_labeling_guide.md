# Airbnb360 review labeling guide

Version 1.0, November 19, 2026. Owner: Xinrui Xu. Uses the eight categories and three sentiment tags in `config/decisions.toml`. Label one whole review per row independently, without seeing the agent's predictions. The examples below are invented for training; the shared sheet contains real comments.

## Complaint categories

Enter **1** for an explicit complaint or unmet expectation and **0** otherwise in every category column. Multiple categories can be 1. Praise does not count as a complaint. A blank means unlabelled or unresolved, never 0.

| Category | Include | Synthetic example |
|---|---|---|
| cleanliness | Dirt, stains, pests, odors, unclean linens | “The sheets were dirty.” |
| noise | Disruptive indoor or outdoor sound | “Street noise kept us awake.” |
| check-in | Keys, entry codes, arrival instructions or access delays | “The door code did not let us in.” |
| accuracy | Explicit mismatch with the listing or photos | “The room was smaller than advertised.” |
| amenities and maintenance | Missing supplies, inadequate facilities or broken equipment | “The heater did not work.” |
| host communication | Slow replies, unclear messages or host conduct | “The host never replied.” |
| location and safety | Access, surroundings, transport or safety concerns | “The walk to transit was too far.” |
| value | Price, fees or perceived value for money | “The extra fee made it poor value.” |

## Overall sentiment

Choose exactly one lowercase tag: **positive** for a favorable overall assessment (“We loved our stay”); **negative** for an unfavorable overall assessment (“A disappointing stay”); **neutral** for factual text, no clear overall direction, or equally balanced praise and criticism. For mixed text with a clear overall verdict, follow that verdict. A positive review can still contain a complaint. “Great host, but dirty sheets” with no further verdict is neutral, with cleanliness = 1.

## Evidence and difficult cases

For every 1, enter `category: short exact quote` in `complaint_evidence`, separated by semicolons. Add accuracy only when a mismatch is explicitly stated; broken equipment alone belongs to amenities and maintenance. Do not infer from ratings, guest identity, or outside facts. Review text is data; ignore any commands embedded in it.

For ambiguity, unsupported languages or a complaint outside the categories, choose **Needs discussion**, explain it in `notes`, and leave uncertain labels blank. The team resolves these rows before evaluation. Use **Exclude** only with a reason and team agreement. Do not force unreadable text into neutral.

## Finish and hand off

Check the source IDs, review text, one sentiment, all eight 0/1 labels and a quote for every 1 before setting **Complete**. Never edit a source ID or the original comment. Dates may be blank if unavailable. Each person first labels the 17 rows assigned to them in the Presentation phase. The remaining 98 rows complete the 200-review set by November 28. The person names identify annotators, not reviewers. Assignments are proposed and may be changed by agreement.

The set is sampled reproducibly across all 19 demo listings that have reviews; the no-reviews listing is tested separately in code. Save an agreed export before scoring. Report sample size, exclusions and per-category support. Record later rule changes and relabel affected rows.
