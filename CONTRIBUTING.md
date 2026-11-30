# For the team

How to write an agent and how to hand in work. The project itself is described in [`README.md`](README.md).
Read [`docs/contracts.md`](docs/contracts.md) first.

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

`state["listing"]` is the same dictionary that `get_listing()` returns. A missing value is NaN. Test it with `pd.isna(value)`.

## How to hand in work

1. Find your task in [Issues](https://github.com/dlr266/engmt5405_finalProject/issues) or on the
   [task board](https://github.com/users/dlr266/projects/1).
2. Make your own branch, named after your task: `git checkout -b market-agent`
3. Push your branch and open a pull request. Write `Closes #` and the issue number in the description.
   For a shared issue with tick boxes, write `Refs #` instead, so the merge does not close it for everyone.
4. Ask David for a review: pick `dlr266` under "Reviewers" on the right side of the pull request.
   Tests must pass. An issue named with `Closes #` closes when the pull request merges.
5. Add the AI tools you used to `AI_USE.md`.

## Where to keep your clone

Keep your clone outside iCloud, OneDrive, or Dropbox folders. Synced folders can damage git files.

## How to change the architecture drawing

1. The editable drawing is `docs/architecture.drawio`. Open it at [app.diagrams.net](https://app.diagrams.net)
   and change it.
2. Export a new PNG over `docs/architecture.png` (File, Export as, PNG).
3. Run `uv run python docs/make_architecture_images.py`. It makes the background of `docs/architecture.png`
   see-through (for the report and slides) and writes `docs/architecture-dark.png`, the dark card the README shows.

The README shows one picture for both GitHub themes. Do not use a `<picture>` tag: the GitHub phone app shows a
broken picture for it. The logo files are `docs/banner.png` (the README header), `docs/logo.png`,
`docs/logo-dark.png`, and the SVG sources `docs/logo.svg` and `docs/logo-dark.svg`.
