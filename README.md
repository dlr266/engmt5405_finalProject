<div align="center">

<img src="docs/banner.png" width="830" alt="Airbnb360">

<p><b>A multi-agent system that helps short-term rental hosts in Chicago decide what to charge,
how they compare with nearby listings, what to fix based on guest reviews,
and whether a property is worth investing in.</b></p>

<p>
<img alt="Python 3.11 or newer" src="https://img.shields.io/badge/Python-3.11%2B-334155?logo=python&logoColor=white">
<img alt="LangGraph" src="https://img.shields.io/badge/workflow-LangGraph-334155">
<img alt="Docker" src="https://img.shields.io/badge/runs%20in-Docker-334155?logo=docker&logoColor=white">
</p>

<p>
<a href="#quick-start">Quick start</a> ·
<a href="#what-it-does">What it does</a> ·
<a href="#results">Results</a> ·
<a href="#how-it-works">How it works</a> ·
<a href="#run-it">Run it</a> ·
<a href="#known-limits">Known limits</a> ·
<a href="#team">Team</a>
</p>

<p><b>Watch the 3-minute demo</b></p>

https://github.com/user-attachments/assets/1523c23e-6be8-4136-9b9d-f38e3500d0b0

<p>If no player shows above, open <a href="docs/demo.mp4">the clip in this repository</a>.</p>

</div>

## Quick start

You need [git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
These four commands need no API key and no data download. Tested on macOS and Linux.

```
git clone https://github.com/dlr266/engmt5405_finalProject.git
cd engmt5405_finalProject
uv sync
uv run streamlit run app/dashboard.py
```

Your browser opens the dashboard. Pick a listing and press **Run analysis**.
The full steps are under [Run it](#run-it).

## What it does

Each step answers one question a host would ask.

- **How do I compare with listings near me?** The market agent picks comparable listings (same room type,
  within 1 km, similar size) and reports their prices.
- **What should I charge?** The pricing agent suggests a nightly price range, with a weekday and a weekend estimate.
- **What should I fix?** The review agent sorts guest complaints into eight categories, each with exact quotes.
- **Is this property worth investing in?** The investment agent computes monthly cash flow for three occupancy
  scenarios, from numbers the host types in. It also shows a registration flag with links to the official Chicago pages.
- **Can I trust these numbers?** The checker computes each observed number from the data a second time and compares
  the two. It does not compute modeled or assumed numbers again, such as a predicted price or a cash flow.
  Its result is PASS, FLAG (a person should look), or FAIL (the run stops).
- **So what do I do?** The strategy agent combines the advice into one plan, in priority order, for the host to approve.

Three rules hold everywhere:

- **Python computes every number.** A language model only classifies review text.
- **Every number has a source.** Each one is an evidence item that names its table, column, and listings.
- **Missing or odd data gives a flag, never a guess.**

## Results

These are the headline numbers. The full table is [`evals/results/evaluation_summary.md`](evals/results/evaluation_summary.md).

- **Pricing: the model misses by $103.69 per night on average.** This is on 4,724 listings it had not seen.
  The median miss is 24.3% of the listing's price, so the error is still large. The simplest guess, the
  neighbourhood median, misses by $141.90. One guess beats the model: the listing's own price three months
  earlier misses by $89.13. A new listing has no earlier price.
- **Price range: 78.0% of real prices fall inside the suggested range.** The aim is 80%.
- **Reviews: an average F1 score of 0.965** over eight complaint categories, on 199 reviews. The lowest category
  scores 0.909. An F1 score runs from 0 to 1. It is high only when the agent misses few complaints and reports few
  that are not there. The reference labels are AI drafts that a person reviewed, not independent ground truth.
- **Checker: 20 of 20 errors planted on purpose were caught, and 0 of 20 clean results were flagged by mistake.**
  The checker was adjusted while looking at these 40 cases. On a second set, which it was never adjusted on,
  it caught 6 of 6 planted errors and flagged 0 of 60 clean results. Six errors is a small sample.
- **Market: 13 of 20 comparable sets were judged usable for market context.** 5 had too little evidence and 2 were
  unsuitable for a direct price comparison. This is a judgment made with the help of ChatGPT, not an accuracy score.
- **Investment: no accuracy score.** The cash flows are scenarios, not booking income. For the example listing the
  base case is -$103.93 a month, and it moves between -$261.74 and +$75.93 when one input changes.
- **Whole workflow: 20 of 20 demo listings run without an error.** All 20 end with checker status FLAG, none with PASS.

Every change made after testing is logged with its number before and after in [`docs/eval_changelog.md`](docs/eval_changelog.md).

## How it works

One listing goes through a fixed chain of steps. Each step adds its result to one shared record, called the state.

<p align="center"><img src="docs/architecture-dark.png" width="830" alt="Airbnb360 architecture: data, LangGraph workflow, host"></p>

The diagram shows the weekly report as planned. Its workflow is now in `workflows/`
(see [Weekly report](#weekly-report-optional)), but a full scheduled run of it has not been shown yet.

The agents are described under [What it does](#what-it-does). Two of them use AI:

- **The pricing agent** uses a gradient boosting model (scikit-learn) trained on the listings data.
- **The review agent** uses Claude Haiku 5.5 to sort guest comments into eight complaint categories and a sentiment.
  Python checks every quote against the review text and does all the counting.

Every other step is plain Python. The steps around the agents:

- **Data pipeline.** Downloads the Inside Airbnb files, checks each checksum, removes reviewer names and IDs,
  and writes cleaned tables and a data report.
- **Load listing.** Looks up one listing. A listing that is not in the data stops the run with a clear message.
- **Dashboard.** Shows each agent's advice, its evidence, the checker status, and the plan.
- **Host approval.** The host ticks a box and presses a button. Only then is the plan saved as approved.
- **Weekly report.** Emails the approved plans once a week.

Tools: Python 3.11 or newer, LangGraph (runs the steps in order), pandas, scikit-learn (the pricing model),
Streamlit (the dashboard), the Claude API (reads the reviews), n8n (sends the weekly email), pytest, GitHub Actions,
and Docker. The exact package versions are locked in `uv.lock`.

<details>
<summary><b>The exact graph, as built in <code>src/graph/build_graph.py</code></b></summary>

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
- If an agent crashes, the run continues. The error goes into `state["errors"]` and the checker reports the missing result.
- If the checker says FAIL, the run stops before the strategy agent.
- The workflow calls `run(state)` in each agent file. When an agent changes, nothing in `src/graph/` needs to change.

</details>

**How the combined plan is made.** The strategy agent makes no model call and computes no new number. It applies three written rules:
a result the checker held back is not used, a price conflict between the market and pricing agents is settled in favour of the
one with the lower uncertainty, and the advice that is left is listed in a set order. The full rules are in
[`docs/strategy_rules.md`](docs/strategy_rules.md).

More detail:

- What every agent takes in and returns: [`docs/contracts.md`](docs/contracts.md)
- The model prompts: [`docs/prompts.md`](docs/prompts.md)
- Every table and column, with data quality notes: [`docs/data_quality_report.md`](docs/data_quality_report.md)
- Each change made after testing, with the number before and after: [`docs/eval_changelog.md`](docs/eval_changelog.md)
- A review, assisted by ChatGPT, of the comparable listings chosen for each of the 20 demo listings: [`docs/market_validation.md`](docs/market_validation.md)
- The Chicago registration rules with their official sources, and how the cash flows change with each input: [`docs/investment_compliance_sensitivity.md`](docs/investment_compliance_sensitivity.md)
- The log of a clean clone that followed this file step by step: [`docs/clean_install_check.md`](docs/clean_install_check.md)

## Run it

Start with the [Quick start](#quick-start). Everything below works with no API key and with the small sample data
that comes with the repository, unless a section says otherwise.

### Run the dashboard

```
uv run streamlit run app/dashboard.py
```

Your browser opens `http://localhost:8501`. Stop the dashboard with Ctrl+C in the terminal.

<p align="center"><img src="docs/dashboard.png" width="760" alt="The Airbnb360 dashboard after one analysis: the market and pricing advice for a demo listing"></p>

1. Pick one of the 20 demo listings.
2. Optional: type a purchase price and loan terms in the left bar to get the three cash flow scenarios.
3. Press **Run analysis**. Each agent gets a panel with its advice, its evidence, and its assumptions.
   Below them are the checker status and the combined plan.
4. To approve a plan, tick the box and press **Approve for weekly report**. The approval is saved as a file in
   `~/.airbnb360/approved` on your computer. The button stays off when the checker says FAIL.

The "Data source" box in the left bar switches between the sample and the full data ("curated").
The full data must be built first (see [Optional steps](#optional-steps)).

### Run one listing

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

### Run the tests and the evaluations

```
uv run pytest
```

The last line should say `passed`. The tests run offline on the sample data and never call a language model.
GitHub runs the same tests on every pull request, and also builds the Docker image and runs them inside it
(`.github/workflows/tests.yml`).

Each evaluation is one command. The results are committed, so you can read them without running anything.

- **The checker.** How many errors planted on purpose it catches, and how many clean results it flags by mistake.<br>
  Run `uv run python -m evals.checker_eval`. Result: `evals/results/checker_eval_summary.md`
- **The whole project in one table.**<br>
  Run `uv run python -m evals.summary_table`. Result: `evals/results/evaluation_summary.md`
- **Pricing backtest.** The model learns from June 2026 prices and is tested on September 2026 prices. Needs the full data.<br>
  Run `uv run python -m models.backtest`. Result: `models/results/backtest_summary.md`
- **Weekend adjustment and nightly rate table.** Needs the full data.<br>
  Run `uv run python -m models.weekend`. Result: `models/results/weekend_adjustment.md`
- **Month factor and two more backtests, from the 2025 data** (March to June, June to September). Needs the full data.<br>
  Run `uv run python -m models.backtest_2025`. Result: `models/results/month_factor_2025.md`
- **Review agent against the labeled reviews.**<br>
  Run `uv run python -m evals.score_reviews --labels data/labels/review_labels_consensus.csv`. Result: `evals/reviews/human_evaluation/summary.md`
- **How often the price conflict rule fires.** Needs the full data and takes about 10 minutes.<br>
  Run `uv run python -m src.graph.conflict_count --data curated`. Result: `docs/strategy_conflict_count.md`

More on the review evaluation is in `evals/reviews/README.md`. More on the checker test set is in `evals/README.md`.
The market agent has no command here. Its comparable sets were reviewed with the help of ChatGPT in
`docs/market_validation.md`.

### Optional steps

<details>
<summary><b>The API key</b></summary>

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

</details>

<details>
<summary><b>Get the full data</b></summary>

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

# the same three tables as the sample, with all 8,695 listings
tables = load_tables("curated")
# one row per listing per date: is the night open?
calendar = load_table("calendar")
# the June 2026 snapshot, for the pricing backtest
june = load_table("listings_2026-06-24")
# a 2025 snapshot: another kind of price (see below)
march_2025 = load_table("listings_2025-03-11")
```

The three 2025 snapshots (`listings_2025-03-11`, `listings_2025-06-17`, `listings_2025-09-22`) hold the host's base
nightly price, not a quote for a sampled stay. Use them only with each other, for the 2025 backtests and the month
factor. Before any code compares two listings tables, call `require_same_price_definition(table_a, table_b)` from
`src/common/data.py`. It stops with an error when the two hold different kinds of price.

The same command rewrites `docs/data_quality_report.md`: the schema, data-quality, and coverage report.
Read it before you trust a column. For example, `bathrooms` is empty in the source file.

To add a snapshot, add it to `data/manifest.json` with its file addresses and run the command again.
The checksum of each new file is recorded on its first download.

</details>

<details>
<summary><b>Docker</b></summary>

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

</details>

<details>
<summary><b>Settings and environment variables</b></summary>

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

</details>

### Weekly report (optional)

After a host approves a plan in the dashboard, the weekly report can send it by email.

- Preview the report as text. This sends nothing: `uv run python -m workflows.weekly_report_preview`
- The n8n workflow is `workflows/airbnb360_weekly_n8n.json`. Setup steps are in `workflows/WEEKLY_REPORT_SETUP.md`.
- The report reads approvals only through `load_approvals()` in `workflows/report_store.py`,
  so a plan nobody approved cannot be in it (see `docs/contracts.md`, section 9).

## Known limits

**The data**

A snapshot is one dated download of the Inside Airbnb data.

- **No real nightly prices.** The public data has no price for each night. A 2026 price is a quote for one sampled
  stay, divided by its nights. The system predicts advertised prices. It does not predict bookings or income.
- **2025 and 2026 prices cannot be compared.** The price field changed meaning between the years. The data pipeline
  builds each 2025 snapshot into its own table and labels every row with its kind of price (`price_definition`).
  `require_same_price_definition()` stops code that tries to compare the two.
- **A closed night is not a booking.** The calendar cannot tell a booked night from a night the host blocked.
- **One city, one snapshot.** The advice is for Chicago and rests on the data of September 19, 2026.

**The models and their evaluation**

- **Pricing error is large.** On listings the model had not seen, it misses by $103.69 per night on average,
  against $141.90 for the neighbourhood median (`models/results/backtest_summary.md`).
- **The weekend estimate may be too high.** The model prices a full weekend stay 48.7% above a full weekday stay.
  Hand-collected December prices for 11 demo listings show about 10% (`models/results/weekend_adjustment.md`).
- **No holiday or seasonal adjustment.** The pricing agent says so in its assumptions. A month factor from the
  three 2025 snapshots is reported in `models/results/month_factor_2025.md`. The pricing agent does not use it,
  because a 2025 price is another kind of price.
- **The review scores are not an independent accuracy measure.** The 200 reference labels are AI drafts that a
  person reviewed. 199 were scored and 1 was left out (`evals/reviews/human_evaluation/summary.md`).
- **The market and investment agents have no accuracy score.** Their rows in
  `evals/results/evaluation_summary.md` are a judgment and an example scenario.
  The market agent's comparable sets were reviewed with the help of ChatGPT for the 20 demo listings on the
  sample data: 13 reasonable with limitations, 5 with insufficient evidence, 2 unsuitable for a direct price
  comparison (`docs/market_validation.md`). That review is a judgment, not an accuracy score.
- **The checker does not compute modeled or assumed numbers again.** It computes observed numbers a second time.
  It checks that a modeled price is a number. It does not check the investment agent's cash flows at all.
- **Every demo listing ends with checker status FLAG, none with PASS.** A FLAG means the numbers check out but a
  person should look. For example, the investment agent always flags that the restricted zone is not verified.

**The product**

- **Investment assumptions are placeholders.** The occupancy and expense values in `config/decisions.toml` have
  no source yet. The cash flows are scenarios, not forecasts. `docs/investment_compliance_sensitivity.md` shows
  how they move when one input changes.
- **Registration flags are information, not legal advice.** The rules behind them, with their official sources,
  are in the same file.
- **The weekly report has not been shown end to end.** A full scheduled run that sends the email is not verified yet
  (`workflows/WEEKLY_REPORT_SETUP.md`).

Note: the system gives advice only. It does not change any listing or make any purchase.

## Team

Airbnb360 is the final project of a team of six for Cornell ENMGT 5405, Applied Artificial Intelligence for Technical Teams.

- **David Reeves:** data pipeline, LangGraph workflow, strategy agent, interface contract<br>
  `src/data_pipeline/`, `src/graph/`, `src/common/`, `docs/`, `data/`
- **Ji Won Park:** Market Intelligence agent<br>
  `src/agents/market.py`
- **Narain Karthik Sathyaprakash:** Dynamic Pricing agent and pricing models<br>
  `src/agents/pricing.py`, `models/`
- **Xinrui Xu:** Guest Review Intelligence agent<br>
  `src/agents/reviews.py`
- **Kezia Mally Puteri:** Investment & Compliance agent, dashboard, weekly report<br>
  `src/agents/investment.py`, `app/`, `workflows/`
- **Ziling Yan:** Checker agent, evaluations, automatic tests, Docker<br>
  `src/agents/checker.py`, `evals/`, `.github/workflows/`, `Dockerfile`

Each agent is one function, `run(state)`, in its own file. Files the whole team shares:

- [`docs/contracts.md`](docs/contracts.md): the interface contract, what every agent takes in and returns
- `config/decisions.toml`: every tunable setting, one section per owner, with a comment on each line
- `tests/`: one test file per module
- `data/sample/`: the small sample dataset for building and testing
- `data/manifest.json`: every source file, with its address, checksum, size, download date, and licence
- [`AI_USE.md`](AI_USE.md): the AI tools each member used
- [`CONTRIBUTING.md`](CONTRIBUTING.md): how the team writes an agent and hands in work

## Data credit

Inside Airbnb, Chicago, snapshots of September 19, 2026 and June 24, 2026 ([insideairbnb.com](https://insideairbnb.com/get-the-data/)),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Three 2025 snapshots (March 11, June 17, and September 22, 2025)
are used only for the 2025 backtests and the month factor. Sources and checksums are in `data/manifest.json`.
Notes on the sample are in `data/sample/README.md`.

- Reviewer names and reviewer IDs are removed when the data is cleaned. Host names are not kept.
- `data/hand_collected/demo_prices.csv` holds prices a team member read by hand from public listing pages.
  No code collects data from Airbnb.

## AI disclosure

- **AI in the product.** The review agent sends guest comments to Claude Haiku 5.5 (`claude-haiku-5-5`) through the Claude API.
  The pricing agent uses a gradient boosting model trained on the listings data. No other step uses a model.
- **AI used to build the project.** Every member used AI tools. Each member's tools, models, and what they
  were used for are listed in [`AI_USE.md`](AI_USE.md).
