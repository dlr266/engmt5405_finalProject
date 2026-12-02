# Clean-install check

The test for task F9 (issue #49): "A clean clone installs and runs by following the README alone. The check log is saved."

This file is that log. Each check is one section. Add a new section for each new check, newest first.

## Check 4. macOS with Docker, no API key. December 2, 2026

This check covers what Checks 1 to 3 could not: a Mac, and the Docker commands in the README.

- **Who ran it:** Ziling Yan, on her own laptop, following the README by hand.
- **Machine:** a Mac with Apple silicon (arm64), macOS 26.6.2, uv 0.12.15, Docker 29.9.2 (Docker Desktop).
- **Code:** a fresh `git clone` of `main` at commit `764c21b`, in a new empty folder.
- **Clean state:** a new folder with nothing left over from earlier work. No `.env` file and no API key.
- **Not clean:** uv already had the packages in its download cache from earlier work on this laptop.

Every command below is copied from `README.md`. Nothing else was needed to make it run.

| # | README section | Command | Result | Seconds |
|---|---|---|---|---|
| 1 | Quick start | `git clone ...` | Cloned. | not timed |
| 2 | Quick start | `uv sync` | Installed every package from `uv.lock`. | not timed |
| 3 | Run the tests and the evaluations | `uv run pytest` | `241 passed` | 13 |
| 4 | Run one listing | `uv run python -m src.graph.run 31630602` | Ended with `errors: none` and "Advice only. Nothing is changed on any listing." | not timed |
| 5 | Docker | `docker build -t airbnb360 .` | Built the image. | not timed |
| 6 | Docker | `docker run --rm airbnb360` | `241 passed` inside the container | 14 |
| 7 | Docker | `docker run --rm airbnb360 uv run python -m src.graph.run 31630602` | Printed the agent results and a plan. | not timed |
| 8 | Docker | `docker run --rm -p 8501:8501 airbnb360 uv run streamlit run app/dashboard.py --server.address 0.0.0.0 --server.headless true` | See "The dashboard" below. | not timed |

### The dashboard

The dashboard was started inside Docker with the README command and opened at `localhost:8501` in Chrome on the Mac.

- The page showed the title Airbnb360, the September 19, 2026 snapshot and the "Advisory only" notice.
- Listing 31630602 was run on the sample data with "Run analysis". The market panel showed 11 priced comparables
  with a median of $120.00, and the pricing panel showed a range of $81 to $218 with a model estimate of $128.

### Not checked in this run

- **Real model answers.** There was no API key.
- **Windows, the n8n workflow and the optional full-data steps.** Only the README commands above were run.
- **A first download of the packages.** They came from uv's cache.

## Check 3. Linux, no API key. December 1, 2026

This check covers the one command the README gained on December 1 (pull request #101), and the steps it needs.
The other commands in the README have not changed since Check 2, so they were not run again.

- **Who ran it:** Claude (Claude Fable 5.2), in David Reeves's daily check. No person watched it.
- **Machine:** a cloud computer with Ubuntu 24.04 (x86_64), uv 0.11.32, Python 3.13.18.
- **Code:** a fresh `git clone` of `main` at commit `dd5e07b`.
- **Clean state:** an empty home folder. No `.env` file and no API key.
- **Not clean:** uv already had the packages in its download cache, so `uv sync` took 1 second. A first install takes longer.

Every command below is copied from `README.md`. Nothing else was needed to make it run.

| # | README section | Command | Result | Seconds |
|---|---|---|---|---|
| 1 | Quick start | `git clone ...` | Cloned. | under 1 |
| 2 | Quick start | `uv sync` | Installed every package from `uv.lock`. | 1 |
| 3 | Run the tests and the evaluations | `uv run pytest` | `241 passed` | 32 |
| 4 | Optional steps | `uv run python -m src.data_pipeline.build` | Downloaded 92 MB (9 files from 5 snapshots). Every checksum matched. Wrote 284 MB to `data/curated/`. The data report came out the same as the committed file. | 15 |
| 5 | Run the tests and the evaluations | `uv run python -m src.graph.conflict_count --data curated` | 8,695 listings, 5,275 price checks, 10 conflicts (0.2%). Wrote the same file that is committed, `docs/strategy_conflict_count.md`. | 573 |

After step 5, `git status` showed no changed file. So a second run of the count, on a fresh clone, gives the same result to the last character.

### Not checked in this run

- **Everything Check 2 lists as not checked** (real model answers, Docker, macOS and Windows, the n8n workflow, a first download of the packages, the pictures and the video).
- **The other README commands.** See Check 2. They are unchanged.
- **Another computer.** The count comes from a fitted pricing model. On another kind of machine, a listing whose price sits right at the edge of its range could change sides.

## Check 2. Linux, no API key. November 30, 2026

This check repeats Check 1 after the README was rewritten (pull requests #92, #93 and #94) and after the 2025 data was added (#85, #87).

- **Who ran it:** Claude (Claude Fable 5.2), in David Reeves's daily check. No person watched it.
- **Machine:** a cloud computer with Ubuntu 24.04 (x86_64), uv 0.11.32, Python 3.13.18.
- **Code:** a fresh `git clone`, then the branch `readme-course-line` (pull request #94), commit `54e1e08`. That is `main` at `7ca4833` plus the newest README.
  Every command in that README is also in the README on `main`, word for word.
- **Clean state:** an empty home folder, so nothing was left over from earlier runs. No `.env` file and no API key.
- **Not clean:** uv already had the packages in its download cache, so `uv sync` took 2 seconds. A first install takes longer.

Every command below is copied from `README.md`. Nothing else was needed to make it run.

| # | README section | Command | Result | Seconds |
|---|---|---|---|---|
| 1 | Quick start | `git clone ...` | Cloned. | under 1 |
| 2 | Quick start | `uv sync` | Installed every package from `uv.lock`. | 2 |
| 3 | Run the tests and the evaluations | `uv run pytest` | `234 passed` (`main` without #94 gives `233 passed`) | 28 |
| 4 | Run one listing | `uv run python -m src.graph.run 31630602` | Printed four agent results, the checker status FLAG, a plan with 4 items, and `errors: none`. | 2 |
| 5 | Run one listing | `uv run python -m src.graph.run 31630602 --json > result.json` | The file is valid JSON. Checker FLAG, a plan with 4 items. | 3 |
| 6 | Optional steps | `uv run python -m src.common.llm` | `mode: fake`, as expected with no key. | 1 |
| 7 | Weekly report | `uv run python -m workflows.weekly_report_preview` | "no human-approved recommendations to send", as expected before any approval. | under 1 |
| 8 | Run the tests and the evaluations | `uv run python -m evals.checker_eval` | 20 of 20 planted errors caught. 0 of 20 clean results flagged. Held out: 6 of 6 and 0 of 60. | 5 |
| 9 | Run the tests and the evaluations | `uv run python -m evals.summary_table` | Wrote the same table that is committed. | 9 |
| 10 | Run the tests and the evaluations | `uv run python -m evals.score_reviews --labels data/labels/review_labels_consensus.csv` | Wrote the same files that are committed. | under 1 |
| 11 | Quick start, Run the dashboard | `uv run streamlit run app/dashboard.py` | See "The dashboard" below. | 10 |
| 12 | Weekly report | `uv run python -m workflows.weekly_report_preview` | After the approval in step 11, the preview shows that listing with its four plan lines and six flags. | under 1 |
| 13 | Optional steps | `uv run python -m src.data_pipeline.build` | Downloaded 92 MB (9 files from 5 snapshots). Every checksum matched. Wrote 284 MB to `data/curated/`: 8,695 listings, 566,654 reviews, 3,173,676 calendar rows, and the three 2025 tables (8,748, 8,604 and 8,660 listings). `docs/data_quality_report.md` came out the same as the committed file. | 12 |
| 14 | Optional steps | `uv run python -m src.graph.run 31630602 --data curated` | Checker FLAG, a plan with 4 items, `errors: none`. | 11 |
| 15 | Run the tests and the evaluations | `uv run python -m models.backtest` | Same summary as committed. See note 2. | 35 |
| 16 | Run the tests and the evaluations | `uv run python -m models.weekend` | Wrote the same files that are committed. | 20 |
| 17 | Run the tests and the evaluations | `uv run python -m models.backtest_2025` | Same summaries and the same month factor file as committed. See note 2. | 60 |

### The dashboard

The dashboard was started with the README command and used through a browser with no screen (Playwright, Chromium).

- The health address `/_stcore/health` answered `ok`.
- The page title was "Airbnb360 | Chicago host advisor" and the "Advisory only" notice was shown.
- Listing 31630602 was run on the sample data with a purchase price of 300000, 20% down, 6% interest, 30 years, and 150 fixed monthly costs.
- The page showed "Checker: FLAG", the plan with 4 items, and the table of three occupancy scenarios
  (cash flow per month: -436.78, -103.93 and 203.3).
- The approve button was off until the box was ticked. After the tick and the click, the page said
  "Approved report saved locally", and one file was in `~/.airbnb360/approved`.

### Notes

1. After step 8, `evals/results/checker_eval_cases.csv` still differs from the committed file in one row (`planted_01`),
   as in Check 1. The four rates are the same. The file needs one rerun and commit by its owner.
2. After steps 15 and 17, four result files differ from the committed ones in a few rows, from the 12th digit on:
   `models/results/backtest_results.csv`, `backtest_2025_mar_jun_results.csv`, `backtest_2025_mar_jun_by_room_type.csv`
   and `backtest_2025_jun_sep_results.csv`. This is rounding noise between computers.
   Every summary file (`.md`) in `models/results/` came out the same as the committed one.

### Not checked in this run

- **Real model answers.** There was no API key, so the review agent gave its offline answer. The README's live check
  (`mode: live`) was not run.
- **Docker.** This machine has no Docker service. GitHub builds the image and runs the tests, one listing, and the
  dashboard inside it on every pull request (`.github/workflows/tests.yml`).
- **macOS and Windows.** Only Linux was used.
- **The n8n workflow.** n8n was not installed. Only the text preview was run.
- **A first download of the packages.** They came from uv's cache.
- **The pictures and the video in the README.** They are checked on GitHub, not by this run.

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
