# Task 4: Canary Rollout Controller

This certificate-level exercise analyzes synthetic canary metrics and compares a simple
5xx-based stop rule across 40 historical runs. It does not contact or change any live service.

## Run the analysis

From the repository root:

```bash
python analyze_canaries.py
python -m unittest discover -s tests -v
```

The analysis writes two SVG charts and `threshold-results.csv`. The selected rule catches
3 of 10 bad runs and falsely rolls back 1 of 30 good runs.

See [TASK-4-REPORT.md](TASK-4-REPORT.md) for the R01/R04 examples, threshold trials, missed
and falsely stopped runs, and the explanation.

All included history data is synthetic and supplied for this exercise.
