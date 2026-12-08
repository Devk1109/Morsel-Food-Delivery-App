"""Run the reproducible order-export batch with local Spark or spark-submit."""
import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

from pyspark.sql import SparkSession, functions as F, Window

SCHEMA = "order_id string, revision int, day string, city string, status string, amount_paise long"


def fixture(path):
    rng = random.Random(82)
    rows = []
    for i in range(1200):
        row = dict(order_id=f"O{i:05}", revision=1,
                   day=str(date(2026, 11, 1) + timedelta(days=i % 30)),
                   city=rng.choice(["Pune", "Gurugram", "Hyderabad"]),
                   status="paid", amount_paise=rng.randrange(9900, 90000))
        rows.append(row)
        if i % 10 == 0:
            rows.append(dict(row, revision=2, status="refunded"))
        if i % 8 == 0:
            rows.append(row.copy())
    rows.extend(dict(rows[i], order_id=f"BAD{i}", amount_paise=-1) for i in range(8))
    rng.shuffle(rows)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def transform(spark, source, dest):
    raw = spark.read.schema(SCHEMA).json(str(source))
    valid = (F.col("order_id").rlike("^O[0-9]+$") & (F.col("revision") > 0)
             & (F.to_date("day").isNotNull()) & (F.length(F.trim("city")) > 0)
             & F.col("status").isin("paid", "refunded") & (F.col("amount_paise") > 0))
    checked = raw.withColumn("valid", F.coalesce(valid, F.lit(False))).cache()
    rejected = checked.filter("NOT valid").drop("valid")
    events = checked.filter("valid").drop("valid").dropDuplicates().cache()
    if events.groupBy("order_id", "revision").count().filter("count > 1").take(1):
        raise ValueError("Conflicting payloads for the same order revision")
    rank = Window.partitionBy("order_id").orderBy(F.desc("revision"))
    latest = events.withColumn("rank", F.row_number().over(rank)).filter("rank = 1").drop("rank")
    latest.createOrReplaceTempView("orders")
    mart = spark.sql("""
        SELECT day, city, count(*) AS orders,
               sum(CASE WHEN status = 'refunded' THEN 1 ELSE 0 END) AS refunds,
               sum(CASE WHEN status = 'paid' THEN amount_paise ELSE 0 END) AS net_paise
        FROM orders GROUP BY day, city
    """).cache()
    for name, frame in [("quarantine", rejected), ("silver", latest), ("gold", mart)]:
        frame.write.mode("overwrite").parquet(str(dest / name))
    rows = [r.asDict() for r in mart.orderBy("day", "city").collect()]
    total, bad = checked.count(), rejected.count()
    summary = dict(input_rows=total, rejected=bad, duplicate_retries=total-bad-events.count(),
                   orders=sum(r["orders"] for r in rows))
    return dict(summary=summary, daily=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path, required=True,
                        help="New local run directory (prevents overwriting another batch)")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = args.source or args.output / "orders.jsonl"
    if args.source is None:
        fixture(source)
    spark = SparkSession.builder.appName("Morsel order analytics").getOrCreate()
    try:
        report = transform(spark, source, args.output)
        (args.output / "report.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report["summary"]))
    finally:
        spark.stop()
