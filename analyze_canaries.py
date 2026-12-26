#!/usr/bin/env python3
"""Analyze historical 5xx rates and compare simple canary stop thresholds."""
import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "history"
THRESHOLDS = (
    (100, 0.0025, 1),
    (100, 0.0050, 1),
    (100, 0.0075, 1),
    (100, 0.0025, 2),
    (100, 0.0050, 2),
    (100, 0.0075, 2),
    (100, 0.0050, 3),
)
SELECTED_RULE = (100, 0.0075, 2)


def load_outcomes():
    with (HISTORY / "outcomes.csv").open(encoding="utf-8", newline="") as stream:
        return {row["run_id"]: row["outcome"] for row in csv.DictReader(stream)}


def load_metrics():
    totals = defaultdict(lambda: {"requests": 0, "errors_5xx": 0})
    with (HISTORY / "canary_metrics.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["run_id"], int(row["minute"]), row["group"])
            totals[key]["requests"] += int(row["requests"])
            totals[key]["errors_5xx"] += int(row["errors_5xx"])

    runs = defaultdict(dict)
    for (run_id, minute, group), values in totals.items():
        runs[run_id].setdefault(minute, {})[group] = values
    return runs


def should_stop(base_requests, base_errors, canary_requests, canary_errors,
                min_canary_requests, min_rate_excess):
    if base_requests <= 0 or canary_requests < min_canary_requests:
        return False
    base_rate = base_errors / base_requests
    canary_rate = canary_errors / canary_requests
    return canary_rate - base_rate > min_rate_excess


def first_stop(minutes, min_canary_requests, min_rate_excess, consecutive_minutes):
    streak = 0
    for minute in sorted(minutes):
        groups = minutes[minute]
        base = groups.get("baseline", {})
        canary = groups.get("canary", {})
        stop_now = should_stop(
            base.get("requests", 0),
            base.get("errors_5xx", 0),
            canary.get("requests", 0),
            canary.get("errors_5xx", 0),
            min_canary_requests,
            min_rate_excess,
        )
        streak = streak + 1 if stop_now else 0
        if streak >= consecutive_minutes:
            return minute
    return None


def write_chart(run_id, minutes, outcome):
    width, height = 800, 440
    left, right, top, bottom = 78, 30, 45, 62
    plot_width, plot_height = width - left - right, height - top - bottom
    minute_ids = sorted(minutes)
    values = {"baseline": [], "canary": []}
    for minute in minute_ids:
        for group in values:
            record = minutes[minute].get(group, {})
            requests = record.get("requests", 0)
            errors = record.get("errors_5xx", 0)
            values[group].append(errors / requests if requests else 0.0)

    ymax = max(0.0025, max((rate for rates in values.values() for rate in rates), default=0)) * 1.15

    def x_at(index):
        return left if len(minute_ids) < 2 else left + index * plot_width / (len(minute_ids) - 1)

    def y_at(rate):
        return top + plot_height * (1 - rate / ymax)

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{left}" y="25" font-family="sans-serif" font-size="18">{run_id} ({outcome}): 5xx error rate by minute</text>',
    ]
    for tick in range(5):
        rate = ymax * tick / 4
        y = y_at(rate)
        elements.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#dddddd"/>')
        elements.append(f'<text x="{left-10}" y="{y+5:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{rate:.2%}</text>')
    elements.extend([
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}" stroke="#333"/>',
        f'<line x1="{left}" y1="{height-bottom}" x2="{width-right}" y2="{height-bottom}" stroke="#333"/>',
        f'<text x="{left + plot_width/2:.1f}" y="{height-18}" text-anchor="middle" font-family="sans-serif" font-size="14">Minute</text>',
        f'<text x="18" y="{top + plot_height/2:.1f}" transform="rotate(-90 18 {top + plot_height/2:.1f})" text-anchor="middle" font-family="sans-serif" font-size="14">5xx error rate</text>',
    ])
    for index, minute in enumerate(minute_ids):
        elements.append(f'<text x="{x_at(index):.1f}" y="{height-bottom+22}" text-anchor="middle" font-family="sans-serif" font-size="11">{minute}</text>')

    colors = {"baseline": "#2563eb", "canary": "#dc2626"}
    for group, rates in values.items():
        points = " ".join(f"{x_at(index):.1f},{y_at(rate):.1f}" for index, rate in enumerate(rates))
        elements.append(f'<polyline fill="none" stroke="{colors[group]}" stroke-width="2.5" points="{points}"/>')
    elements.extend([
        f'<line x1="{width-220}" y1="27" x2="{width-190}" y2="27" stroke="{colors["baseline"]}" stroke-width="3"/>',
        f'<text x="{width-183}" y="32" font-family="sans-serif" font-size="13">Baseline</text>',
        f'<line x1="{width-110}" y1="27" x2="{width-80}" y2="27" stroke="{colors["canary"]}" stroke-width="3"/>',
        f'<text x="{width-73}" y="32" font-family="sans-serif" font-size="13">Canary</text>',
        "</svg>",
    ])
    chart_dir = ROOT / "charts"
    chart_dir.mkdir(exist_ok=True)
    (chart_dir / f"{run_id}-error-rates.svg").write_text("\n".join(elements) + "\n", encoding="utf-8")


def main():
    outcomes = load_outcomes()
    runs = load_metrics()
    for run_id in ("R01", "R04"):
        print(f"\n{run_id} ({outcomes[run_id]})")
        print("minute baseline_rate canary_rate baseline_n canary_n")
        for minute in sorted(runs[run_id]):
            groups = runs[run_id][minute]
            base = groups.get("baseline", {})
            canary = groups.get("canary", {})
            base_n, canary_n = base.get("requests", 0), canary.get("requests", 0)
            base_rate = base.get("errors_5xx", 0) / base_n if base_n else 0.0
            canary_rate = canary.get("errors_5xx", 0) / canary_n if canary_n else 0.0
            print(f"{minute:02d} {base_rate:.4%} {canary_rate:.4%} {base_n} {canary_n}")
        write_chart(run_id, runs[run_id], outcomes[run_id])

    bad_runs = {run for run, outcome in outcomes.items() if outcome == "bad"}
    good_runs = set(outcomes) - bad_runs
    rows = []
    print("\nmin_requests rate_excess consecutive bad_caught/10 good_false_rollbacks/30")
    for min_requests, excess, consecutive in THRESHOLDS:
        stopped = {
            run for run, minutes in runs.items()
            if first_stop(minutes, min_requests, excess, consecutive) is not None
        }
        caught, false_rollbacks = stopped & bad_runs, stopped & good_runs
        rows.append({
            "selected": (min_requests, excess, consecutive) == SELECTED_RULE,
            "min_canary_requests": min_requests,
            "rate_excess": excess,
            "consecutive_minutes": consecutive,
            "bad_caught": len(caught),
            "bad_missed": len(bad_runs - caught),
            "good_false_rollbacks": len(false_rollbacks),
            "good_kept": len(good_runs - false_rollbacks),
            "bad_caught_ids": ";".join(sorted(caught)),
            "bad_missed_ids": ";".join(sorted(bad_runs - caught)),
            "good_false_rollback_ids": ";".join(sorted(false_rollbacks)),
        })
        print(f"{min_requests} {excess:.2%} {consecutive} {len(caught)}/10 {len(false_rollbacks)}/30")

    with (ROOT / "threshold-results.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    min_requests, excess, consecutive = SELECTED_RULE
    stopped = {
        run for run, minutes in runs.items()
        if first_stop(minutes, min_requests, excess, consecutive) is not None
    }
    caught, false_rollbacks = stopped & bad_runs, stopped & good_runs
    print(
        f"\nSelected rule: at least {min_requests} canary requests and a 5xx rate "
        f"over baseline by more than {excess:.2%} for {consecutive} consecutive minutes."
    )
    print(f"Selected result: caught {len(caught)}/10 bad; false rollback on {len(false_rollbacks)}/30 good.")


if __name__ == "__main__":
    main()
