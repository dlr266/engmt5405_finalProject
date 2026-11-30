# Airbnb360

A team of AI agents that helps short-term rental hosts in Chicago decide what to charge, how they compare
with nearby listings, what to fix based on guest reviews, and whether a property is worth investing in.
ENMGT 5405 Applied AI, final project.

The system gives advice only. It does not change any listing or make any purchase.

**In this file:**
[How it works](#how-it-works) ·
[Set up](#set-up-about-five-minutes) ·
[Run one listing](#run-one-listing) ·
[Run the dashboard](#run-the-dashboard) ·
[The API key](#the-api-key-optional) ·
[Get the full data](#get-the-full-data-optional) ·
[Tests and evaluations](#run-the-tests-and-the-evaluations) ·
[Docker](#docker-optional) ·
[Weekly report](#weekly-report-optional) ·
[Settings](#settings) ·
[Known limits](#known-limits) ·
[Where things are](#where-things-are) ·
[For the team](#for-the-team) ·
[Data credit](#data-credit) ·
[AI disclosure](#ai-disclosure)

## How it works

One listing goes through a fixed chain of steps. Each step adds its result to one shared record (the "state").
A checker recomputes the numbers before anything reaches the host. The host approves a plan by hand.

![Airbnb360 architecture: data, LangGraph workflow, host](docs/architecture.png)

The editable drawing is `docs/architecture.drawio`. Open it at [app.diagrams.net](https://app.diagrams.net),
change it, and export a new PNG over `docs/architecture.png` (File, Export as, PNG).
The diagram was drawn before the weekly report workflow was added. That workflow is now in `workflows/`
(see [Weekly report](#weekly-report-optional)). A full scheduled run of it has not been shown yet.

| Step | Code | Owner | What it does | Python or AI |
|---|---|---|---|---|
| Data pipeline | `src/data_pipeline/` | David Reeves | Downloads the Inside Airbnb files, checks each checksum, removes reviewer names and IDs, and writes cleaned tables and a data report. | Python |
| Load listing | `src/graph/build_graph.py` | David Reeves | Looks up one listing. A listing that is not in the data stops the run with a clear message. | Python |
| Market agent | `src/agents/market.py` | Jiwon Park | Picks comparable listings (same room type, within 1 km, similar size) and reports their prices. | Python |
| Pricing agent | `src/agents/pricing.py`, `models/` | Narain | Suggests a nightly price range, with a weekday and a weekend estimate. | AI: a gradient boosting model (scikit-learn) trained on the listings data |
| Review agent | `src/agents/reviews.py` | Xinrui Xu | Sorts guest comments into eight complaint categories and a sentiment. Python checks every quote against the review text and does all the counting. | AI: Claude Haiku 5.5 (`claude-haiku-5-5`) |
| Investment agent | `src/agents/investment.py` | Kezia Mally Puteri | Computes monthly cash flow for three occupancy scenarios from numbers the host types in. Shows a registration flag with links to the official Chicago pages. | Python |
| Checker | `src/agents/checker.py` | Ziling Yan | Recomputes every observed number from the data and returns PASS, FLAG, or FAIL. | Python |
| Strategy agent | `src/graph/strategy.py` | David Reeves | Combines the advice into one plan with three written rules. It makes no model call and computes no new number. | Python |
| Dashboard | `app/dashboard.py` | Kezia Mally Puteri | Shows each agent's advice, its evidence, the checker status, and the plan. | Python (Streamlit) |
| Host approval | `workflows/report_store.py` | Kezia Mally Puteri | The host ticks a box and presses a button. Only then is the plan saved as approved. | Human |
| Weekly report | `workflows/` | Kezia Mally Puteri | An n8n workflow that emails the approved plans once a week. | n8n |

Tools: Python 3.11 or newer, LangGraph for the workflow, pandas, scikit-learn,
Streamlit, the Claude API, n8n, pytest, GitHub Actions, and Docker. The exact package versions are locked in `uv.lock`.

More detail:

- What every agent takes in and returns: [`docs/contracts.md`](docs/contracts.md)
- The model prompts: [`docs/prompts.md`](docs/prompts.md)
- Every table and column, with data quality notes: [`docs/data_quality_report.md`](docs/data_quality_report.md)
- Each change made after testing, with the number before and after: [`docs/eval_changelog.md`](docs/eval_changelog.md)
- A hand review of the comparable listings chosen for each of the 20 demo listings: [`docs/market_validation.md`](docs/market_validation.md)
- The log of a clean clone that followed this file step by step: [`docs/clean_install_check.md`](docs/clean_install_check.md)

## Set up (about five minutes)

1. Install [git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
   uv installs the right Python version and every package for you.
2. Clone the repository and install everything:
   ```
   git clone https://github.com/dlr266/engmt5405_finalProject.git
   cd engmt5405_finalProject
   uv sync
   ```
3. Run the tests. They need no API key and cost nothing. The last line should say `passed`:
   ```
   uv run pytest
   ```

Keep your clone outside iCloud, OneDrive, or Dropbox folders. Synced folders can damage git files.

Everything in this file works with no API key and with the small sample data that comes with the repository,
unless a section says otherwise.

## Run one listing

One command runs one listing through every agent and prints one combined result:

```
uv run python -m src.graph.run 31630602
```

- The number is a listing ID. The 20 demo listing IDs are in `data/sample/demo_listings.csv`.
- The output shows each agent's advice and evidence, every check the checker made, and the combined plan.
- Add `--json` to print the whole final state as JSON:
  `uv run python -m src.graph.run 31630602 --json > result.json`
- Add `--data curated` to read the full tables instead of the sample (see "Get the full data" below).
- With no API key, the review agent says "Review classification is unavailable." That is the expected answer
  offline. It never invents review findings.

The steps, as built in `src/graph/build_graph.py`:

```mermaid
graph TD;
    start([start]) --> load_listing;
    load_listing -. listing not found .-> stop([end]);
    load_listing --> market_agent;
    market_agent --> pricing_agent;
    pricing_agent --> reviews_agent;
    reviews_agent --> investment_agent;
    investment_agent --> checker_agent;
    checker_agent -. FAIL .-> stop;
    checker_agent -- PASS or FLAG --> strategy_agent;
    strategy_agent --> stop;
```

- Each step reads the shared state and fills in its own key (see `docs/contracts.md`).
- `state["listing"]` is the same dictionary that `get_listing()` returns. A missing value is NaN. Test it with `pd.isna(value)`.
- If an agent crashes, the run continues. The error goes into `state["errors"]` and the checker reports the missing result.
- If the checker says FAIL, the run stops before the strategy agent.
- The workflow calls `run(state)` in each agent file. When an agent changes, nothing in `src/graph/` needs to change.

### How the combined plan is made

The strategy agent (`src/graph/strategy.py`) makes no LLM call and computes no new number. It applies three written rules:

1. **Checker rule.** A result the checker held is not used.
2. **Price conflict rule.** The market and pricing evidence are each compared with the listing's own price.
   Market points higher when the median of the comparable listings is more than 5% above the listing's price,
   and lower when it is more than 5% below. Pricing points higher when the listing's price is below the whole
   suggested range, and lower when it is above the whole range. A price inside the range means "keep it".
   If one agent points higher and the other lower, only the agent with the lower uncertainty is followed.
   On a tie, market is followed, because its number is observed and the pricing range is modeled.
   The rule that was used is written into `strategy["conflict_rule"]`.
3. **Order rule.** The advice that is left is listed in the order set in the settings file.

For the price check to run, the two agents must use these claim IDs for one evidence item each:

| Agent | Claim ID | Value |
|---|---|---|
| Market | `market.median_price` | Median price of the comparable listings, USD per night |
| Pricing | `pricing.range_low` | Low end of the suggested price range, USD per night |
| Pricing | `pricing.range_high` | High end of the suggested price range, USD per night |

If an item is missing, or the listing has no short-stay price, nothing is set aside and
`conflict_rule` says why, starting with `Not checked:`. The order, the claim IDs, the 5% band, and the
tie winner are in the `[strategy]` section of `config/decisions.toml`.

## Run the dashboard

```
uv run streamlit run app/dashboard.py
```

Your browser opens `http://localhost:8501`. Stop the dashboard with Ctrl+C in the terminal.

1. Pick one of the 20 demo listings.
2. Optional: type a purchase price and loan terms in the left bar to get the three cash flow scenarios.
3. Press **Run analysis**. Each agent gets a panel with its advice, its evidence, and its assumptions.
   Below them are the checker status and the combined plan.
4. To approve a plan, tick the box and press **Approve for weekly report**. The approval is saved as a file in
   `~/.airbnb360/approved` on your computer. The button stays off when the checker says FAIL.

The "Data source" box in the left bar switches between the sample and the full data ("curated").
The full data must be built first (see below).

## The API key (optional)

Only the review agent calls a language model. Without a key everything still runs, and the tests never need one.
To see real review findings:

1. Copy `.env.example` to `.env`.
2. Paste an Anthropic API key after `ANTHROPIC_API_KEY=`.
3. Check it works: `uv run python -m src.common.llm`. It should print `mode: live` and a one-word reply.

Never commit `.env`. Git already ignores it.

- Every model call goes through one function, `ask_llm()` in `src/common/llm.py`.
- Each answer is saved in `.cache/llm/` on your computer, so the same question is never paid for twice.
- The model name is set in the `[llm]` section of `config/decisions.toml`.
- To force a mode, set the environment variable `AIRBNB360_LLM_MODE` to `fake` or `live`. The tests always force `fake`.

## Get the full data (optional)

The sample in `data/sample/` holds the 20 demo listings, their neighbours, and their reviews. It is enough to run
and test everything. To get every Chicago listing, run one command:

```
uv run python -m src.data_pipeline.build
```

It downloads about 95 MB from Inside Airbnb, checks each file against the checksum in `data/manifest.json`,
and writes the cleaned tables to `data/curated/` (about 290 MB, never committed). Then use the full data:

```
uv run python -m src.graph.run 31630602 --data curated
```

In Python:

```python
from src.common.data import load_table, load_tables

tables = load_tables("curated")              # same three tables as the sample, with all 8,695 listings
calendar = load_table("calendar")            # one row per listing per date: is the night open?
june = load_table("listings_2026-06-24")     # the June 2026 snapshot, for the pricing backtest
march_2025 = load_table("listings_2025-03-11")   # a 2025 snapshot: another kind of price (see below)
```

The three 2025 snapshots (`listings_2025-03-11`, `listings_2025-06-17`, `listings_2025-09-22`) hold the host's base
nightly price, not a quote for a sampled stay. Use them only with each other, for the 2025 backtests and the month
factor. Before any code compares two listings tables, call `require_same_price_definition(table_a, table_b)` from
`src/common/data.py`. It stops with an error when the two hold different kinds of price.

The same command rewrites `docs/data_quality_report.md`: the schema, data-quality, and coverage report.
Read it before you trust a column. For example, `bathrooms` is empty in the source file.

To add a snapshot, add it to `data/manifest.json` with its file addresses and run the command again.
The checksum of each new file is recorded on its first download.

## Run the tests and the evaluations

```
uv run pytest
```

The tests run offline, in fake model mode, on the sample data. GitHub runs the same tests on every pull request,
and also builds the Docker image and runs them inside it (`.github/workflows/tests.yml`).

Each evaluation is one command. The results are committed, so you can read them without running anything.

| What it measures | Command | Needs | Result file |
|---|---|---|---|
| The checker: planted errors caught, clean results flagged by mistake | `uv run python -m evals.checker_eval` | nothing | `evals/results/checker_eval_summary.md` |
| One table for the whole project | `uv run python -m evals.summary_table` | nothing | `evals/results/evaluation_summary.md` |
| Pricing backtest: June 2026 prices predict September 2026 prices | `uv run python -m models.backtest` | full data | `models/results/backtest_summary.md` |
| Weekend adjustment and nightly rate table | `uv run python -m models.weekend` | full data | `models/results/weekend_adjustment.md` |
| Month factor from the 2025 snapshots, and two 2025 backtests (March to June, June to September) | `uv run python -m models.backtest_2025` | full data | `models/results/month_factor_2025.md` |
| Review agent against the labeled reviews | `uv run python -m evals.score_reviews --labels data/labels/review_labels_consensus.csv` | nothing | `evals/reviews/human_evaluation/summary.md` |

More on the review evaluation is in `evals/reviews/README.md`. More on the checker test set is in `evals/README.md`.
The market agent has no command here. Its comparable sets were reviewed by hand in `docs/market_validation.md`.

## Docker (optional)

The image holds the code, the locked packages, and the sample data. It needs [Docker](https://docs.docker.com/get-docker/).

```
docker build -t airbnb360 .
docker run --rm airbnb360
docker run --rm airbnb360 uv run python -m src.graph.run 31630602
docker run --rm -p 8501:8501 airbnb360 uv run streamlit run app/dashboard.py --server.address 0.0.0.0 --server.headless true
```

The first line builds the image. The second runs the tests inside it. The third runs one listing.
The fourth starts the dashboard: open `http://localhost:8501`.
To use real model answers, pass your local key file: add `--env-file .env` after `--rm`. Never copy the key into the image.

## Weekly report (optional)

After a host approves a plan in the dashboard, the weekly report can send it by email.

- Preview the report as text. This sends nothing: `uv run python -m workflows.weekly_report_preview`
- The n8n workflow is `workflows/airbnb360_weekly_n8n.json`. Setup steps are in `workflows/WEEKLY_REPORT_SETUP.md`.
- The report reads approvals only through `load_approvals()` in `workflows/report_store.py`,
  so a plan nobody approved cannot be in it (see `docs/contracts.md`, section 9).

## Settings

Every tunable value is in one file, `config/decisions.toml`, with a comment on each line and one section per owner.
Code reads it with `load_settings()`. Values are not hard-coded in the modules.

Environment variables (all optional):

| Variable | What it does | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Turns on real model answers. Put it in `.env`. | not set (offline) |
| `AIRBNB360_LLM_MODE` | `fake` or `live`. Overrides the line above. | follows the key |
| `AIRBNB360_DATA` | `sample` or `curated`. Which tables every module reads. | `sample` |
| `AIRBNB360_REPORT_DIR` | Folder for approved plans. | `~/.airbnb360/approved` |
| `AIRBNB360_SAVED_RUN_DIR` | Folder for the dashboard's saved runs. | `~/.airbnb360/saved_runs` |
| `AIRBNB360_REPORT_TOKEN` | Password for the local feed the weekly report reads. | not set |
| `AIRBNB360_REPORT_HOST` | Network address of that feed. | `127.0.0.1` |
| `AIRBNB360_REPORT_PORT` | Port of that feed. | `8765` |

## Known limits

- **No real nightly prices.** The public data has no price for each night. A 2026 price is a quote for one sampled
  stay, divided by its nights. The system predicts advertised prices. It does not predict bookings or income.
- **Never compare 2025 and 2026 prices.** The price field changed meaning between the years. The data pipeline
  builds each 2025 snapshot into its own table and labels every row with its kind of price (`price_definition`).
  `require_same_price_definition()` stops code that tries to compare the two.
- **Pricing error is large.** On held-out listings the model misses by $103.69 per night on average,
  against $141.90 for the neighbourhood median (`models/results/backtest_summary.md`).
- **The weekend estimate may be too high.** The model prices a full weekend stay 48.7% above a full weekday stay.
  Hand-collected December prices for 11 demo listings show about 10% (`models/results/weekend_adjustment.md`).
- **No holiday or seasonal adjustment.** The pricing agent says so in its assumptions. A month factor from the
  three 2025 snapshots is reported in `models/results/month_factor_2025.md`. The pricing agent does not use it,
  because a 2025 price is another kind of price.
- **Review scores are not independent accuracy.** The 200 reference labels are AI drafts that a person reviewed
  (`evals/reviews/human_evaluation/summary.md`).
- **Every demo listing ends with checker status FLAG, none with PASS.** A FLAG means the numbers check out but a
  person should look. For example, the investment agent always flags that the restricted zone is not verified.
- **Investment assumptions are placeholders.** The occupancy and expense values in `config/decisions.toml` have
  no source yet. The cash flows are scenarios, not forecasts.
- **Registration flags are information, not legal advice.**
- **A closed night is not a booking.** The calendar cannot tell a booked night from a night the host blocked.
- **The market and investment agents have no measured evaluation** (`evals/results/evaluation_summary.md`).
  The market agent's comparable sets were reviewed by hand for the 20 demo listings on the sample data:
  13 reasonable with limitations, 5 with insufficient evidence, 2 unsuitable for a direct price comparison
  (`docs/market_validation.md`). That review is a judgment, not an accuracy score.
- **The weekly report has not been shown end to end.** A full scheduled run that sends the email is not verified yet
  (`workflows/WEEKLY_REPORT_SETUP.md`).
- **One city, one snapshot.** Chicago, September 19, 2026.

## Where things are

| Path | Owner | What it holds |
|---|---|---|
| `docs/contracts.md` | David Reeves | **Read this first.** What every agent takes in and returns. |
| `docs/` | David Reeves | Architecture drawing, prompts, data report, evaluation changelog, comparable-set review, clean-install check |
| `config/decisions.toml` | one section per owner | Tunable settings. Do not hard-code these values. |
| `src/common/` | David Reeves | Shared helpers: contract, state, settings, data loader, Claude API helper |
| `src/data_pipeline/` | David Reeves | Download and cleaning scripts |
| `src/graph/` | David Reeves | The LangGraph workflow and the strategy agent |
| `src/agents/market.py` | Jiwon Park | Market Intelligence agent |
| `src/agents/pricing.py`, `models/` | Narain | Dynamic Pricing agent |
| `src/agents/reviews.py` | Xinrui Xu | Guest Review Intelligence agent |
| `src/agents/investment.py` | Kezia Mally Puteri | Investment & Compliance agent |
| `src/agents/checker.py` | Ziling Yan | Checker agent |
| `app/`, `workflows/` | Kezia Mally Puteri | Streamlit dashboard, n8n weekly report |
| `tests/`, `evals/` | each owner, Ziling Yan | One test file per module, evaluation results |
| `data/sample/` | David Reeves | Small sample dataset for building and testing |
| `data/manifest.json` | David Reeves | Every source file: address, checksum, size, download date, licence |
| `Dockerfile`, `.github/workflows/` | Ziling Yan | Container image and the automatic tests |
| `AI_USE.md` | everyone | The AI tools each member used |

Every agent in this table is built and on `main`. Each agent is one function, `run(state)`, in its own file.

## For the team

### How to write your agent

```python
from src.common.contracts import make_evidence, make_result, make_source
from src.common.config import load_settings
from src.common.data import load_tables
from src.common.llm import ask_llm


def run(state):
    tables = load_tables()                      # sample data
    settings = load_settings()["market"]        # your section of the settings file
    ...
    return make_result(agent="market", recommendation=..., evidence=[...],
                       assumptions=[...], uncertainty="low", flags=[])
```

Rules for all code:

1. Python computes every number. Use the LLM only to explain or classify.
2. Every number in your output is an evidence item with a source.
3. Call the LLM only through `ask_llm()`. Pass a realistic `fake_reply` so your tests run offline.
4. Missing or odd data returns a flag. Never guess a value.
5. Edit only your own files. To change a shared file, ask David.
6. Never compare 2025 prices with 2026 prices. The price field changed meaning.

### How to hand in work

1. Find your task in [Issues](https://github.com/dlr266/engmt5405_finalProject/issues) or on the
   [task board](https://github.com/users/dlr266/projects/1).
2. Make your own branch, named after your task: `git checkout -b market-agent`
3. Push your branch and open a pull request. Write `Closes #` and the issue number in the description.
   For a shared issue with tick boxes, write `Refs #` instead, so the merge does not close it for everyone.
4. Ask David for a review: pick `dlr266` under "Reviewers" on the right side of the pull request.
   Tests must pass. An issue named with `Closes #` closes when the pull request merges.
5. Add the AI tools you used to `AI_USE.md`.

## Data credit

Inside Airbnb, Chicago, snapshots of September 19, 2026 and June 24, 2026 ([insideairbnb.com](https://insideairbnb.com/get-the-data/)),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Three 2025 snapshots (March 11, June 17, and September 22, 2025)
are used only for the 2025 backtests and the month factor. Sources and checksums are in `data/manifest.json`.
Notes on the sample are in `data/sample/README.md`.

- Reviewer names and reviewer IDs are removed when the data is cleaned. Host names are not kept.
- `data/hand_collected/demo_prices.csv` holds prices a team member read by hand from public listing pages.
  No code collects data from Airbnb.

## AI disclosure

- **AI in the product.** The review agent sends guest comments to Claude Haiku 5.5 through the Claude API.
  The pricing agent uses a gradient boosting model trained on the listings data. No other step uses a model.
- **AI used to build the project.** Every member used AI coding tools. Each member's tools, models, and what they
  were used for are listed in [`AI_USE.md`](AI_USE.md).
