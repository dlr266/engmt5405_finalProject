# Airbnb360 review labeling guide

Version 1.2, November 20, 2026. Owner: Xinrui Xu. Uses the eight categories and three sentiment tags in `config/decisions.toml`. The workflow is AI-assisted labeling with human review. Xinrui Xu confirmed review of all 200 rows. Slots 1–100 were reviewed on November 19, 2026 and slots 101–200 on November 20, 2026. There are 199 included rows and one excluded comment with no usable content. The examples below are invented for training; the shared sheet contains real comments.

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

The sheet records Reviewed for all 200 rows, based on Xinrui’s confirmation. human_reviewer is Xinrui Xu. reviewed_at is 2026-11-19 for slots 1–100 and 2026-11-20 for slots 101–200. status is Complete for the 199 included rows and Exclude for slot 189, whose comment is only a period. Its review record is retained, but it is excluded from scoring. Never edit source IDs or comments. Earlier assigned_to names preserve proposed allocation only and do not identify label authors. The Presentation and Final phase tags remain scheduling context.

The set is sampled reproducibly across all 19 demo listings that have reviews; the no-reviews listing is tested separately in code. Save an actually reviewed export before scoring. Report the reference method as AI-assisted and human-reviewed, alongside sample size, exclusions and per-category support. Reused model drafts are not independent ground truth. Record later rule changes and relabel affected rows.
