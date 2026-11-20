# Airbnb360 review labeling guide

Version 1.1, November 20, 2026. Owner: Xinrui Xu. Uses the eight categories and three sentiment tags in `config/decisions.toml`. The workflow is AI-assisted labeling with human review. Xinrui will review the AI-generated drafts before finalizing the dataset. Human review is currently pending. The examples below are invented for training; the shared sheet contains real comments.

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

The sheet contains 199 AI drafts and one comment consisting only of a period that needs discussion. Check each original comment, correct the sentiment and all eight 0/1 labels, and verify every supporting quote. After actual human review, record human_review_status as Reviewed, the actual human_reviewer and reviewed_at, then set status to Complete. Keep all review fields pending until review occurs. Never edit source IDs or comments. Earlier assigned_to names preserve proposed allocation only and do not identify label authors. The Presentation and Final phase tags remain scheduling context.

The set is sampled reproducibly across all 19 demo listings that have reviews; the no-reviews listing is tested separately in code. Save an actually reviewed export before scoring. Report the reference method as AI-assisted and human-reviewed, alongside sample size, exclusions and per-category support. Reused model drafts are not independent ground truth. Record later rule changes and relabel affected rows.
