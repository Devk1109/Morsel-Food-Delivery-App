"""Load a reconciled gold snapshot into an existing BigQuery dataset."""
import argparse
import re
from pathlib import Path


def publish(dataset, directory):
    from google.cloud import bigquery
    if not re.fullmatch(r"[a-z][a-z0-9-]+\.[a-zA-Z_][a-zA-Z0-9_]*", dataset):
        raise ValueError("Expected project.dataset")
    parts = sorted(directory.glob("part-*.parquet"))
    if not parts or not (directory / "_SUCCESS").exists():
        raise ValueError("A completed Spark gold output directory is required")
    from uuid import uuid4
    client = bigquery.Client(project=dataset.split(".")[0])
    staging = f"{dataset}.morsel_stage_{uuid4().hex}"
    config = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.PARQUET)
    try:
        for part in parts:
            with part.open("rb") as stream:
                client.load_table_from_file(stream, staging, job_config=config).result()
        client.query(f"""
            CREATE OR REPLACE TABLE `{dataset}.morsel_daily`
            PARTITION BY day CLUSTER BY city AS
            SELECT CAST(day AS DATE) AS day, city, orders, refunds, net_paise
            FROM `{staging}`
        """).result()
    finally:
        client.delete_table(staging, not_found_ok=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dataset")
    p.add_argument("gold_directory", type=Path)
    args = p.parse_args()
    publish(args.dataset, args.gold_directory)
