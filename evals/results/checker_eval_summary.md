# Checker test set results (issue #19)

Made by `uv run python -m evals.checker_eval` on the sample data. Every case is in `checker_eval_cases.csv`.

| Measure | Result |
|---|---|
| Catch rate | 20 of 20 planted errors caught (100%) |
| False flag rate | 0 of 20 clean results flagged by mistake (0%) |

Clean results are the real pricing agent's output for the 20 demo listings. Each planted case breaks one thing
in one of those results. A FLAG that only passes on the agent's own flags or high uncertainty is not counted
as a catch or as a mistake.

## Planted errors

| Case | Error | Checker status | Caught |
|---|---|---|---|
| planted_01 | observed number raised by 10% | FAIL | yes |
| planted_02 | observed number multiplied by 10 | FAIL | yes |
| planted_03 | listing ID that does not exist added to the source | FAIL | yes |
| planted_04 | current price says it comes from a different listing | FAIL | yes |
| planted_05 | source column that does not exist | FAIL | yes |
| planted_06 | median labelled as a max | FAIL | yes |
| planted_07 | number in the advice with no evidence item | FLAG | yes |
| planted_08 | number in the advice changed so it no longer matches its evidence | FLAG | yes |
| planted_09 | modeled value written as text | FAIL | yes |
| planted_10 | agent result missing, as if the agent crashed | FAIL | yes |
| planted_11 | observed number raised by 10% | FAIL | yes |
| planted_12 | observed number multiplied by 10 | FAIL | yes |
| planted_13 | listing ID that does not exist added to the source | FAIL | yes |
| planted_14 | current price says it comes from a different listing | FAIL | yes |
| planted_15 | source column that does not exist | FAIL | yes |
| planted_16 | median labelled as a max | FAIL | yes |
| planted_17 | number in the advice with no evidence item | FLAG | yes |
| planted_18 | number in the advice changed so it no longer matches its evidence | FLAG | yes |
| planted_19 | modeled value written as text | FAIL | yes |
| planted_20 | agent result missing, as if the agent crashed | FAIL | yes |

## Missed errors

None.
