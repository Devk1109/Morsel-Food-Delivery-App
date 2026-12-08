"""Reconcile the demo Spark output against an independent Python calculation."""
import json
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1])
report = json.loads((root / "report.json").read_text())
latest = {}
for line in (root / "orders.jsonl").read_text().splitlines():
    row = json.loads(line)
    if row["amount_paise"] <= 0:
        continue
    key = row["order_id"]
    if key not in latest or row["revision"] > latest[key]["revision"]:
        latest[key] = row
expected = defaultdict(lambda: [0, 0, 0])
for r in latest.values():
    totals = expected[r["day"], r["city"]]
    totals[0] += 1
    totals[1] += int(r["status"] == "refunded")
    totals[2] += r["amount_paise"] if r["status"] == "paid" else 0
actual = {(r["day"], r["city"]): [r["orders"], r["refunds"], r["net_paise"]] for r in report["daily"]}
assert len(actual) == len(report["daily"]) and actual == expected
assert report["summary"] == dict(input_rows=1478, rejected=8, duplicate_retries=150, orders=1200)
print(f"Reconciled {len(actual)} daily city totals and all four quality counters.")
