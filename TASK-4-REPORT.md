# Task 4: Canary Rollout Controller

## Historical examples

`analyze_canaries.py` aggregates each run's route-level rows into per-minute request and
5xx totals for the baseline and canary.

- **R01 (good):** at minute 1, the canary rate is 1/169 = 0.5917%, while the baseline rate
  is 1/1,513 = 0.0661%. The canary rate returns to zero at minute 2, so this is a short spike.
- **R04 (bad):** at minute 3, the canary rate is 2/201 = 0.9950%, versus 4/1,972 = 0.2028%
  for baseline. At minute 4, it is 4/233 = 1.7167%, versus 3/2,047 = 0.1466%. The bad
  canary stays elevated for consecutive minutes.

The charts show the baseline and canary 5xx rates by minute:

- [R01 good-run chart](charts/R01-error-rates.svg)
- [R04 bad-run chart](charts/R04-error-rates.svg)

## Rule and threshold trials

The rule stops a run when the canary has at least 100 requests in each of two consecutive
minutes, and its 5xx rate is more than the selected margin above the baseline in both
minutes. The analysis tried seven combinations of rate margin and consecutive minutes.

| Minimum canary requests | Rate above baseline | Consecutive minutes | Bad caught | Good false rollbacks |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.25 percentage points | 1 | 8/10 | 22/30 |
| 100 | 0.50 percentage points | 1 | 7/10 | 13/30 |
| 100 | 0.75 percentage points | 1 | 6/10 | 7/30 |
| 100 | 0.25 percentage points | 2 | 5/10 | 8/30 |
| 100 | 0.50 percentage points | 2 | 3/10 | 3/30 |
| 100 | **0.75 percentage points** | **2** | **3/10** | **1/30** |
| 100 | 0.50 percentage points | 3 | 2/10 | 1/30 |

The selected setting favors fewer false rollbacks over catching more bad releases. It catches
R04, R26 and R30; it misses R08, R12, R17, R22, R33, R37 and R39. It falsely rolls back good
run R06. The complete machine-readable results, including run IDs, are in
[threshold-results.csv](threshold-results.csv).

## Tests

Run from the repository root:

```bash
python -m unittest discover -s tests -v
```

All four tests pass. They cover a clear error-rate increase, insufficient canary traffic,
baseline rates that are already higher, and the two-consecutive-minute requirement.

## Explanation

The most dangerous historical failure is R17, where a configuration typo caused errors on every route. That kind of failure can affect all users, not just one feature. The selected rule requires at least 100 canary requests and two consecutive minutes with a 5xx rate more than 0.75 percentage points above baseline. It catches 3 of the 10 bad releases and falsely rolls back 1 of the 30 good releases. It misses R17 and six other bad releases, so it is not safe to use as the only release gate. A script is better than checking by hand because it applies the same aggregation and threshold to every minute of every run. It also makes false alarms and missed failures measurable across all 40 runs. People must still review latency and 4xx failures, which this 5xx-only rule does not detect.
