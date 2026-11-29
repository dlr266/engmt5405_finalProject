# Clean-install check

The test for task F9 (issue #49): "A clean clone installs and runs by following the README alone. The check log is saved."

This file is that log. Each check is one section. Add a new section for each new check, newest first.

## Check 1. Linux, no API key. November 25, 2026

- **Who ran it:** Claude (Claude Fable 5.2), in David Reeves's daily check. No person watched it.
- **Machine:** a cloud computer with Ubuntu 24.04 (x86_64), uv 0.11.32, Python 3.13.18.
- **Code:** a fresh `git clone` of the branch `task-f9-readme-architecture`, commit `020a7f6`. That is `main` at `4b2550c` plus the new README.
- **Clean state:** an empty home folder, so nothing was left over from earlier runs. No `.env` file and no API key.
- **Not clean:** uv already had the packages in its download cache, so `uv sync` took 3 seconds. A first install takes longer.

Every command below is copied from `README.md`. Nothing else was needed to make it run.

| # | README section | Command | Result | Seconds |
|---|---|---|---|---|
| 1 | Set up | `git clone ...` | Cloned. | under 1 |
| 2 | Set up | `uv sync` | Installed every package from `uv.lock`. | 3 |
| 3 | Set up | `uv run pytest` | `221 passed` | 25 |
| 4 | Run one listing | `uv run python -m src.graph.run 31630602` | Printed four agent results, the checker status FLAG, a plan with 4 items, and `errors: none`. | 3 |
| 5 | Run one listing | `uv run python -m src.graph.run 31630602 --json > result.json` | The file is valid JSON with all 12 state keys. | 2 |
| 6 | The API key | `uv run python -m src.common.llm` | `mode: fake`, as expected with no key. | under 1 |
| 7 | Weekly report | `uv run python -m workflows.weekly_report_preview` | "no human-approved recommendations to send", as expected before any approval. | under 1 |
| 8 | Tests and evaluations | `uv run python -m evals.checker_eval` | 20 of 20 planted errors caught. 0 of 20 clean results flagged. Held out: 6 of 6 and 0 of 60. | 5 |
| 9 | Tests and evaluations | `uv run python -m evals.summary_table` | Wrote the same table that is committed. 20 of 20 demo listings ran. | 8 |
| 10 | Tests and evaluations | `uv run python -m evals.score_reviews --labels data/labels/review_labels_consensus.csv` | Wrote the same files that are committed. | under 1 |
| 11 | Run the dashboard | `uv run streamlit run app/dashboard.py` | See "The dashboard" below. | 8 |
| 12 | Weekly report | `uv run python -m workflows.weekly_report_preview` | After the approval in step 11, the preview shows that listing with its four plan lines. | under 1 |
| 13 | Get the full data | `uv run python -m src.data_pipeline.build` | Downloaded 78 MB. Every checksum matched. Wrote 278 MB to `data/curated/`: 8,695 listings, 566,654 reviews, 3,173,676 calendar rows. `docs/data_quality_report.md` came out the same as the committed file. | 9 |
| 14 | Get the full data | `uv run python -m src.graph.run 31630602 --data curated` | Checker FLAG, a plan with 4 items, `errors: none`. | 12 |
| 15 | Tests and evaluations | `uv run python -m models.backtest` | Same results as committed. See note 2. | 38 |
| 16 | Tests and evaluations | `uv run python -m models.weekend` | Wrote the same files that are committed. | 19 |

### The dashboard

The dashboard was started with the README command and used through a browser with no screen (Playwright, Chromium).

- The health address `http://localhost:8501/_stcore/health` answered `ok`.
- The page title was "Airbnb360 | Chicago host advisor" and the "Advisory only" notice was shown.
- Listing 31630602 was run with a purchase price of 300000, 20% down, 6% interest, 30 years, and 150 fixed monthly costs.
- All four agent panels appeared, with "Checker: FLAG" and the table of three occupancy scenarios.
- The approve button was off until the box was ticked. After the tick and the click, the page said
  "Approved report saved locally", and one file was in `~/.airbnb360/approved`.

### Notes

1. After step 8, `evals/results/checker_eval_cases.csv` differs from the committed file in one row (`planted_01`).
   The committed row has an extra FLAG line about "$126" that the checker no longer writes. The four rates are the same.
   The file needs one rerun and commit by its owner.
2. After step 15, `models/results/backtest_results.csv` differs in two ridge rows, from the 12th digit on.
   This is rounding noise between computers. Every rounded number in `backtest_summary.md` is the same.
3. Step 5 leaves `result.json` in the folder. Git now ignores that file.

### Not checked in this run

- **Real model answers.** There was no API key, so the review agent gave its offline answer. The README's live check
  (`mode: live`) was not run.
- **Docker.** This machine has no Docker service. GitHub builds the image and runs the tests, one listing, and the
  dashboard inside it on every pull request (`.github/workflows/tests.yml`).
- **macOS and Windows.** Only Linux was used.
- **The n8n workflow.** n8n was not installed. Only the text preview was run.
- **A first download of the packages.** They came from uv's cache.
