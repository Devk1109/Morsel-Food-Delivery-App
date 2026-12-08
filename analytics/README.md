# Morsel order analytics

A standalone portfolio project for reconciling order-export snapshots. The public dashboard serves the checked-in result of a local PySpark batch. All records are synthetic. The pipeline never connects to the food-delivery app or reads customer information.

## Reproduce

With Python 3.11, an installed JDK and PySpark 3.5.5, run from this directory:

```sh
python -m pip install pyspark==3.5.5
spark-submit --master 'local[2]' --conf spark.sql.shuffle.partitions=4 pipeline.py --output run-01
python verify.py run-01
cp run-01/report.json report.json
python -m http.server 8000
```

Open localhost:8000. Use a new output directory per run. A failed job can leave partial files there. Publish only after verification. For another compatible JSON Lines export, pass --source path/to/export.jsonl. The verifier is specific to the deterministic demo fixture.

## Data contract and lineage

| Layer | Grain | Transformation |
| --- | --- | --- |
| Raw export | One submitted revision or retry | Order ID, positive revision, ISO business date, city, paid/refunded status, integer gross amount in paise |
| Quarantine | One invalid input | Reject missing required values, malformed IDs/dates, unknown status and nonpositive amounts |
| Silver Parquet | One order | Collapse identical events, fail on conflicting payloads for the same revision, keep highest revision |
| Gold Parquet | One date and city | Count orders and full refunds; sum amounts only for paid orders |
| Dashboard JSON | Daily city aggregates plus run counters | Reconcile every group against independent Python totals before publishing |

The demo models full refunds and attributes each order to its latest recorded business date and city. This is a full snapshot batch, sized to allow its daily aggregates to fit in driver memory. It does not model partial refunds or incremental change capture.

## Optional BigQuery destination

Install google-cloud-bigquery, configure Application Default Credentials, and use an existing BigQuery dataset for which you have table creation and query access. Run `python publish_bigquery.py project-id.dataset run-01/gold`. This replaces the morsel_daily table in the dataset. A unique staging table collects all Parquet parts before a single CREATE OR REPLACE publishes the result, partitioned by day and clustered by city. The hosted demo uses the local Parquet output; the cloud load was not executed.
