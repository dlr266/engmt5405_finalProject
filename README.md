# Airbnb360

A team of AI agents that helps short-term rental hosts in Chicago decide what to charge, how they compare
with nearby listings, what to fix based on guest reviews, and whether a property is worth investing in.
ENMGT 5405 Applied AI, final project.

The system gives advice only. It does not change any listing or make any purchase.

## Set up (about five minutes)

1. Install [git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Clone the repository and install everything:
   ```
   git clone https://github.com/dlr266/engmt5405_finalProject.git
   cd engmt5405_finalProject
   uv sync
   ```
3. Run the tests. They need no API key and cost nothing:
   ```
   uv run pytest
   ```
4. Make your own branch, named after your module:
   ```
   git checkout -b market-agent
   ```

Keep your clone outside iCloud, OneDrive, or Dropbox folders. Synced folders can damage git files.

## The API key

Only needed when you want real model answers. Tests never need it.

1. Copy `.env.example` to `.env`.
2. Paste the shared key after `ANTHROPIC_API_KEY=`.
3. Check it works: `uv run python -m src.common.llm`

Never commit `.env`. Git already ignores it.

## Where things are

| Path | Owner | What it holds |
|---|---|---|
| `docs/contracts.md` | David Reeves | **Read this first.** What every agent takes in and returns. |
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

Every agent in this table is built and on `main`. Each agent is one function, `run(state)`, in its own file.

## Run the whole workflow

One command runs one listing through every agent and prints one combined result:

```
uv run python -m src.graph.run 31630602
```

- The number is a listing ID. The 20 demo listing IDs are in `data/sample/demo_listings.csv`.
- Add `--json` to print the whole final state as JSON, for example to save it for the dashboard:
  `uv run python -m src.graph.run 31630602 --json > result.json`
- Add `--data curated` to read the full tables instead of the sample (see "Full data" below).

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
- The workflow calls `run(state)` in each agent file. When you change your agent, nothing in `src/graph/` needs to change.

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

## How to write your agent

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

## How to hand in work

1. Find your task in [Issues](https://github.com/dlr266/engmt5405_finalProject/issues) or on the
   [task board](https://github.com/users/dlr266/projects/1).
2. Push your branch and open a pull request. Write `Closes #` and the issue number in the description.
3. Tests must pass. One teammate approves. The issue closes when the pull request merges.
4. Add the AI tools you used to `AI_USE.md`.

## Data

Inside Airbnb, Chicago snapshot of September 19, 2026 (insideairbnb.com), licensed CC BY 4.0.
Sources and checksums are in `data/manifest.json`. Notes on the sample are in `data/sample/README.md`.

### Full data (optional)

The sample in `data/sample/` is enough to build and test your module. To get every Chicago listing, run one command:

```
uv run python -m src.data_pipeline.build
```

It downloads about 80 MB from Inside Airbnb, checks each file against the checksum in `data/manifest.json`,
and writes the cleaned tables to `data/curated/` (about 290 MB, never committed). Then:

```python
from src.common.data import load_table, load_tables

tables = load_tables("curated")              # same three tables as the sample, with all 8,695 listings
calendar = load_table("calendar")            # one row per listing per date: is the night open?
june = load_table("listings_2026-06-24")     # the June 2026 snapshot, for the pricing backtest
```

The same command rewrites `docs/data_quality_report.md`: the schema, data-quality, and coverage report.
Read it before you trust a column. For example, `bathrooms` is empty in the source file.

To add a snapshot, add it to `data/manifest.json` with its file addresses and run the command again.
The checksum of each new file is recorded on its first download.
