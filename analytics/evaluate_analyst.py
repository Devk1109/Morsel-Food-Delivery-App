import json
from pathlib import Path
from analyst import build

report = json.loads(Path(__file__).with_name("report.json").read_text())
graph = build(report)
for question, city, expected in [
    ("How many orders were placed?", "All", "orders"),
    ("What were net sales?", "Pune", "net_paise"),
    ("How many refunds?", "Hyderabad", "refunds"),
    ("What was revenue?", "Gurugram", "net_paise"),
    ("How many orders were refunded?", "All", "refunds"),
    ("Describe tomorrow's weather", "All", None),
    ("What were net sales?", "Mumbai", None),
]:
    result = graph.invoke({"question": question, "city": city})
    assert result.get("metric") == expected, (question, result)
    if expected:
        assert result["evidence"]["value"] == sum(
            row[expected] for row in report["daily"] if city in ("All", row["city"]))
    else:
        assert "evidence" not in result
print("Passed 7 metric routing, aggregation and abstention cases.")
