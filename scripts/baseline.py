"""Offline inference checks: load the model and predict without a server.

Run from the project root:
    python scripts/baseline.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.inference import InvalidInputError, predict  # noqa: E402

DATA = ROOT / "data" / "example_requests.csv"


def load_requests():
    with DATA.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    rows = load_requests()
    if not rows:
        raise SystemExit("No example requests found.")
    for row in rows:
        result = predict(int(row["tenure_months"]), float(row["monthly_charges_usd"]))
        assert 0.0 <= result["churn_probability"] <= 1.0
        print(row, "->", result)

    invalid = [(-1, 60), (5, 501), (True, 20), (3, float("nan")), (3, float("inf"))]
    for tenure, charges in invalid:
        try:
            predict(tenure, charges)
        except InvalidInputError:
            pass
        else:
            raise AssertionError(f"Invalid input accepted: {(tenure, charges)}")

    print("Offline inference and invalid-input checks passed. No server was started.")


if __name__ == "__main__":
    main()
