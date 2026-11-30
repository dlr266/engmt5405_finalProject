# Checker and quality assurance report section draft

Owner: Ziling Yan. Written on November 29, 2026 from the merged code and saved results on main.

## Method

The checker runs after the four advisor agents and before the strategy agent. It reads every agent result in the shared state and returns PASS, FLAG or FAIL, a list of invalid sources, the items it holds back, and a trace of every check it ran. A FAIL stops the workflow, so the strategy agent never sees bad evidence and the host gets no plan to approve. The strategy agent also leaves out any agent or claim the checker holds.

For each agent result the checker looks at four things.

1. The result exists and follows the shared contract in `docs/contracts.md`. A missing or broken result is a FAIL.
2. Every evidence item points to listing IDs that exist in the data for the run's snapshot. A missing source gives the status set in `config/decisions.toml`, which is FAIL. The checker never falls back to another snapshot's table.
3. Every observed number is recomputed from the source table with the named calculation, such as median, mean, count or value, and must match within 1%. Rounding to whole dollars is accepted. Modeled values must be numbers.
4. Every number written in the advice text must match an evidence value exactly, or its rounded or percent form. Review evidence is checked too. Each review ID must belong to the listing, each quote must appear word for word in that review, and a count must equal the number of distinct reviews it cites.

Agent flags and high uncertainty give a FLAG, not a FAIL, so the host sees them without the plan being blocked. The tolerance and the three statuses are settings in `config/decisions.toml` under `[checker]`.

## Measured results

The checker test set plants one error into a copy of a real agent result and checks that the checker catches it. Results are in `evals/results/checker_eval_summary.md`.

| Measure | Result |
|---|---|
| Planted errors caught, tuning set | 20 of 20 |
| Clean results flagged by mistake, tuning set | 0 of 20 |
| Planted errors caught, held-out set | 6 of 6 |
| Clean results flagged by mistake, held-out set | 0 of 60 |

The tuning set covers ten error types planted twice into the 20 demo pricing results. The checker was fixed while looking at these 40 cases, so they are not a fresh test. The held-out set uses the real market, investment and review results for the same 20 listings, which the checker was never tuned on, plus six errors planted after the fixes with no checker change. Six errors is a small sample, so the held-out catch rate is a check rather than a precise number.

Over the 20 demo listings the whole workflow ran without an error on all 20, and the checker returned FLAG on all 20 with no FAIL, so every listing reached a plan for host review.

## Improvements found by testing

The first run of the test set flagged 18 of 20 clean pricing results by mistake. Real pricing evidence used a "value as listed" calculation and whole dollar rounding that the checker did not accept. After the fix the false flag rate was 0 of 20. One planted error was missed because a changed number in the advice text was within 1% of a different evidence number. Text numbers now need an exact match, and the catch rate went from 19 of 20 to 20 of 20. After David's review the held-out set was added so the reported rates no longer rely only on cases the fixes were tuned on. All three changes are logged in `docs/eval_changelog.md`.

## Testing, CI and Docker

Every pull request runs the full test suite on GitHub Actions with no API key, so model calls stay offline. The same workflow builds the Docker image, runs the tests inside it, runs the workflow on a demo listing, and starts the dashboard and checks that it responds. The suite now has over 200 tests. The checker part includes 24 checker tests, a test that reruns the checker test set and asserts its rates, a dashboard test that opens the app, runs an analysis and checks all six panels, and a test for the project evaluation table.

There are 28 adversarial tests. They cover review text that tries to give the model instructions, model replies with invented complaints, fake review IDs or quotes, bad investment inputs, unknown listing IDs and evidence with values like NaN, infinity or text IDs. They found one real bug. A loan term under about two weeks rounded to zero months and the investment agent raised an error. Kezia fixed it in #69, and the test now passes.

## Responsible AI and limits

The checker checks that numbers and quotes trace back to the data. It does not check whether a model's judgment is right, for example whether a complaint was put in the right category, and it does not check modeled values such as predicted prices or assumed occupancy beyond making sure they are numbers. A PASS means the evidence is traceable, not that the advice is correct. The data is a historical snapshot, so a correct number can still be out of date. The host keeps the final decision.

Sources: `src/agents/checker.py`, `tests/test_checker.py`, `tests/test_adversarial.py`, `evals/checker_eval.py`, `evals/results/`, `.github/workflows/tests.yml`, `Dockerfile` and `docs/eval_changelog.md`. AI assistance is recorded in `AI_USE.md`.
