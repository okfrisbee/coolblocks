"""Regenerate historical summary tables and robustness checks from the released observations."""

import argparse
from pathlib import Path

import pandas as pd

from coolblocks.history import annual_history, balanced_history, history_context, sensitivity_checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("analysis/historical_heat/results"))
    args = parser.parse_args()
    rows = pd.read_csv("data/historical/observations.csv", dtype={"unit_id": str})
    context = history_context(rows)
    annual = annual_history(context)
    summary = balanced_history(annual)
    tables = {"tracts.csv": summary, "summers.csv": annual, "sensitivity.csv": sensitivity_checks(context)}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(args.output / name, index=False, float_format="%.8g")
    print(f"Summarized {len(context)} observations on {context.date.nunique()} dates")


if __name__ == "__main__":
    main()
