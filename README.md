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
These four commands require no API key and no data download. They were tested on macOS and Linux.

```
git clone https://github.com/dlr266/engmt5405_finalProject.git
cd engmt5405_finalProject
uv sync
uv run streamlit run app/dashboard.py
```

The dashboard opens in your browser. Select a listing and press **Run analysis**.
Detailed instructions are under [Run it](#run-it).

## What it does

Airbnb360 reviews one listing at a time and answers the questions a host would ask.

- **How does my listing compare with others nearby?** The market agent finds comparable listings (same room type,
  within 1 km, similar guest capacity) and reports what they charge.
- **What should I charge?** The pricing agent recommends a nightly price range, with separate estimates for
  weekdays and weekends.
- **What should I fix?** The review agent groups guest complaints into eight categories and supports each one with
  exact quotes from the reviews.
- **Is the property worth investing in?** The investment agent calculates monthly cash flow under three occupancy
  scenarios, using the purchase and loan figures the host enters. It also shows whether the listing displays a
  city registration number, with links to the official Chicago rules.
- **Can I trust these numbers?** The checker recalculates every figure that is read directly from the data and
  confirms that it matches. It does not recalculate predicted prices or cash flow scenarios. Its result is PASS,
  FLAG (a person should review something), or FAIL (the analysis stops).
- **What should I do first?** The strategy agent combines the advice into one plan, ordered by priority, which the
  host must approve.

Three design rules apply throughout:

- **Every number is calculated in code.** A language model is used only to classify review text.
- **Every number is traceable.** Each one records the table, column, and listings it came from.
- **Missing or unreliable data is flagged, never estimated.**

## Results

We tested each part of the system. The headline results are below, and the full table is in
[`evals/results/evaluation_summary.md`](evals/results/evaluation_summary.md).

- **Pricing: estimates are off by $103.69 per night on average.** The model was trained on June 2026 prices and
  tested on September 2026 prices, on 4,724 listings it had not seen. The typical error is 24.3% of the listing's
  price, which is still large. The model is more accurate than a simple benchmark, the median price in the same
  neighbourhood, which is off by $141.90. It is less accurate than the listing's own price from three months
  earlier, which is off by $89.13. The model is therefore most useful for a new listing that has no price history.
- **Price range: 78.0% of actual prices fell within the recommended range.** The target was 80%.
- **Reviews: an average F1 score of 0.965 across the eight complaint categories.** F1 is a standard accuracy
  measure from 0 to 1. It is high only when the agent finds most real complaints and reports few false ones.
  The lowest category scored 0.909. The test used 199 reviews. The reference labels were drafted by AI and then
  reviewed by a person, so the score shows agreement with those labels, not independently verified accuracy.
- **Checker: it caught 20 of 20 deliberately inserted errors and raised no false alarms on 20 correct results.**
  The checker was adjusted using these 40 cases, so we ran a second test on cases it had never seen. There it
  caught 6 of 6 inserted errors and raised no false alarms on 60 correct results. Six errors is a small sample.
- **Market: 13 of 20 sets of comparable listings were judged usable.** Five had too little evidence and two were
  unsuitable for a direct price comparison. This is a qualitative review assisted by ChatGPT, not an accuracy score.
- **Investment: not scored for accuracy.** The cash flows are scenarios based on assumed occupancy, not actual
  booking income. For the example listing the base case is -$103.93 per month, and it ranges from -$261.74 to
  +$75.93 when a single input is changed.
- **Full workflow: all 20 demo listings ran without errors.** All 20 finished with a checker status of FLAG and
  none with PASS.

Every change made after testing is recorded, with the measurement before and after, in [`docs/eval_changelog.md`](docs/eval_changelog.md).

## How it works

Each listing passes through the same steps in a fixed order. Each step adds its result to a shared record that
the later steps can read.

<p align="center"><img src="docs/architecture-dark.png" width="830" alt="Airbnb360 architecture: data, LangGraph workflow, host"></p>

The diagram labels the weekly report as planned. Its workflow has since been built in `workflows/`
(see [Weekly report](#weekly-report-optional)), but a full scheduled run has not yet been verified.

The agents are described under [What it does](#what-it-does). Two of them use AI:

- **The pricing agent** uses a gradient boosting model (scikit-learn), a standard machine learning method,
  trained on the listings data.
- **The review agent** uses Claude Haiku 5.5 to assign each guest comment a sentiment and any of eight complaint
  categories. Python code verifies every quote against the review text and does all the counting.

All other steps are ordinary Python code. The supporting steps are:

- **Data pipeline.** Downloads the Inside Airbnb files, verifies each download against a recorded checksum,
  removes reviewer names and IDs, and writes cleaned tables and a data quality report.
- **Load listing.** Retrieves the selected listing. If the listing is not in the data, the analysis stops with a
  clear message.
- **Dashboard.** Displays each agent's advice and evidence, the checker status, and the combined plan.
- **Host approval.** A plan is saved as approved only after the host ticks a box and presses a button.
- **Weekly report.** Emails the approved plans once a week.

Tools: Python 3.11 or newer, LangGraph (runs the steps in order), pandas, scikit-learn (the pricing model),
Streamlit (the dashboard), the Claude API (classifies the reviews), n8n (sends the weekly email), pytest,
GitHub Actions, and Docker. The exact package versions are locked in `uv.lock`.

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

- Each step reads the shared record (the "state") and fills in its own entry (see `docs/contracts.md`).
- If an agent fails, the run continues. The error is recorded in `state["errors"]` and the checker reports the missing result.
- If the checker returns FAIL, the run stops before the strategy agent.
- The workflow calls `run(state)` in each agent file, so an agent can change without any change in `src/graph/`.

</details>

**How the combined plan is made.** The strategy agent uses no AI model and calculates nothing new. It applies
three written rules. Advice that the checker held back is left out. When the market and pricing agents point in
opposite directions on price, the agent with the lower uncertainty is followed. The remaining advice is listed in
a fixed priority order. The full rules are in [`docs/strategy_rules.md`](docs/strategy_rules.md).

More detail:

- What every agent takes in and returns: [`docs/contracts.md`](docs/contracts.md)
- The model prompts: [`docs/prompts.md`](docs/prompts.md)
- Every table and column, with data quality notes: [`docs/data_quality_report.md`](docs/data_quality_report.md)
- Each change made after testing, with the number before and after: [`docs/eval_changelog.md`](docs/eval_changelog.md)
- A review, assisted by ChatGPT, of the comparable listings chosen for each of the 20 demo listings: [`docs/market_validation.md`](docs/market_validation.md)
- The Chicago registration rules with their official sources, and how the cash flows change with each input: [`docs/investment_compliance_sensitivity.md`](docs/investment_compliance_sensitivity.md)
- The log of a clean clone that followed this file step by step: [`docs/clean_install_check.md`](docs/clean_install_check.md)

## Run it

Start with the [Quick start](#quick-start). Unless a section says otherwise, everything below works without an
API key, using the small sample dataset included in the repository.

### Run the dashboard

```
uv run streamlit run app/dashboard.py
```

The dashboard opens at `http://localhost:8501`. To stop it, press Ctrl+C in the terminal.

<p align="center"><img src="docs/dashboard.png" width="760" alt="The Airbnb360 dashboard after one analysis: the market and pricing advice for a demo listing"></p>

1. Select one of the 20 demo listings.
2. Optional: enter a purchase price and loan terms in the sidebar to see the three cash flow scenarios.
3. Press **Run analysis**. Each agent has a panel showing its advice, evidence, and assumptions.
   The checker status and the combined plan appear below the panels.
4. To approve a plan, tick the box and press **Approve for weekly report**. The approval is saved as a file in
   `~/.airbnb360/approved` on your computer. The button is disabled when the checker returns FAIL.

The "Data source" box in the sidebar switches between the sample data and the full data ("curated").
The full data must be built first (see [Optional steps](#optional-steps)).

### Run one listing

A single command runs one listing through every agent and prints the combined result:

```
uv run python -m src.graph.run 31630602
```

- The number is a listing ID. The 20 demo listing IDs are in `data/sample/demo_listings.csv`.
- The output shows each agent's advice and evidence, every check the checker made, and the combined plan.
- Add `--json` to print the whole final state as JSON:
  `uv run python -m src.graph.run 31630602 --json > result.json`
- Add `--data curated` to read the full tables instead of the sample (see "Get the full data" below).
- Without an API key, the review agent reports "Review classification is unavailable." This is the expected
  result offline. The agent never invents review findings.

### Run the tests and the evaluations

```
uv run pytest
```

The last line of the output should say `passed`. The tests run offline on the sample data and never call a language model.
GitHub runs the same tests on every pull request, and also builds the Docker image and runs them inside it
(`.github/workflows/tests.yml`).

Each evaluation is a single command. The results are saved in the repository, so you can read them without running anything.

- **The checker.** How many deliberately inserted errors it catches, and how many correct results it flags by mistake.<br>
  Run `uv run python -m evals.checker_eval`. Result: `evals/results/checker_eval_summary.md`
- **The whole project in one table.**<br>
  Run `uv run python -m evals.summary_table`. Result: `evals/results/evaluation_summary.md`
- **Pricing test on past data (backtest).** The model is trained on June 2026 prices and tested on September 2026 prices. Needs the full data.<br>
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
The market agent has no evaluation command. Its comparable listings were reviewed with the help of ChatGPT in
`docs/market_validation.md`.

### Optional steps

<details>
<summary><b>The API key</b></summary>

Only the review agent calls a language model. Everything runs without a key, and the tests never need one.
To see real review findings:

1. Copy `.env.example` to `.env`.
2. Paste an Anthropic API key after `ANTHROPIC_API_KEY=`.
3. Check it works: `uv run python -m src.common.llm`. It should print `mode: live` and a one-word reply.

Never commit `.env`. Git already ignores it.

- Every model call goes through one function, `ask_llm()` in `src/common/llm.py`.
- Each answer is saved in `.cache/llm/` on your computer, so the same request is never paid for twice.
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

Every adjustable setting is in one file, `config/decisions.toml`, with a comment on each line and one section per owner.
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

Once a host approves a plan in the dashboard, the weekly report can send it by email.

- Preview the report as text. This sends nothing: `uv run python -m workflows.weekly_report_preview`
- The n8n workflow is `workflows/airbnb360_weekly_n8n.json`. Setup steps are in `workflows/WEEKLY_REPORT_SETUP.md`.
- The report reads approvals only through `load_approvals()` in `workflows/report_store.py`,
  so a plan nobody approved cannot be in it (see `docs/contracts.md`, section 9).

## Known limits

**The data**

A snapshot is one dated download of the Inside Airbnb data.

- **Prices are advertised prices, not actual prices.** The public data has no price for each night. Each 2026
  price is a quote for one sample stay, divided by its number of nights. The system predicts advertised prices.
  It does not predict bookings or income.
- **2025 and 2026 prices are not comparable.** The price field changed meaning between the two years. The data
  pipeline stores each 2025 snapshot in its own table and labels every row with its price type (`price_definition`).
  `require_same_price_definition()` stops any code that tries to compare the two.
- **A closed night is not necessarily a booking.** The calendar does not distinguish a booked night from a night
  the host blocked.
- **One city, one date.** The advice covers Chicago only and is based on the data of September 19, 2026.

**The models and their evaluation**

- **Pricing error is large.** On listings the model had not seen, estimates are off by $103.69 per night on
  average, compared with $141.90 for the neighbourhood median (`models/results/backtest_summary.md`).
- **Weekend estimates may be too high.** The model prices a full weekend stay 48.7% above a full weekday stay.
  December prices collected by hand for 11 demo listings show a difference of about 10%
  (`models/results/weekend_adjustment.md`).
- **No holiday or seasonal adjustment.** The pricing agent states this in its assumptions. A monthly adjustment
  factor was calculated from the three 2025 snapshots (`models/results/month_factor_2025.md`). The pricing agent
  does not use it, because 2025 prices are a different price type.
- **Review scores are not independently verified.** The 200 reference labels were drafted by AI and reviewed by
  a person. 199 were scored and one was excluded (`evals/reviews/human_evaluation/summary.md`).
- **The market and investment agents have no accuracy score.** Their rows in
  `evals/results/evaluation_summary.md` are a qualitative review and an example scenario. The market agent's
  comparable listings were reviewed with the help of ChatGPT for the 20 demo listings on the sample data:
  13 sets were reasonable with limitations, 5 had insufficient evidence, and 2 were unsuitable for a direct
  price comparison (`docs/market_validation.md`).
- **The checker does not recalculate predicted or assumed figures.** It recalculates figures that are read
  directly from the data. For a predicted price it only confirms that the value is a number. It does not check
  the investment agent's cash flows.
- **Every demo listing finishes with a checker status of FLAG, none with PASS.** FLAG means the checked figures
  match but a person should review something. For example, the investment agent always flags that the listing's
  restricted-zone status has not been verified.

**The product**

- **Investment assumptions are placeholders.** The occupancy and expense rates in `config/decisions.toml` are not
  yet based on a source. The cash flows are scenarios, not forecasts. `docs/investment_compliance_sensitivity.md`
  shows how they change when a single input changes.
- **Registration flags are informational, not legal advice.** The rules behind them, with their official sources,
  are in the same file.
- **The weekly report has not been verified end to end.** A full scheduled run that sends the email has not yet
  been confirmed (`workflows/WEEKLY_REPORT_SETUP.md`).

Note: the system is advisory only. It does not change any listing or make any purchase.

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
- `config/decisions.toml`: every adjustable setting, one section per owner, with a comment on each line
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
