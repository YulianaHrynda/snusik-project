# Databricks notebook source
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.abspath("../src"))

from ask_prozorro import details, feed

for name in ("catalog", "prefix", "region_prefix", "skip_ingest"):
    dbutils.widgets.text(name, "")
catalog = dbutils.widgets.get("catalog")
prefix = dbutils.widgets.get("prefix")

# COMMAND ----------

for layer in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{prefix}_{layer}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {catalog}.{prefix}_bronze.landing")

# COMMAND ----------

landing = Path(f"/Volumes/{catalog}/{prefix}_bronze/landing")
for folder in ("feed", "details"):
    (landing / folder).mkdir(exist_ok=True)

if dbutils.widgets.get("skip_ingest") != "true":
    today = datetime.now(feed.KYIV).date()
    loaded = [date.fromisoformat(p.parent.name.split("=")[1]) for p in (landing / "feed").glob("*/part.jsonl.gz")]
    start = max(loaded) + timedelta(days=1) if loaded else today - timedelta(days=3)
    feed.run(start, today, landing / "feed", workers=4, max_rps=4)
    details.run(landing / "feed", landing / "details", dbutils.widgets.get("region_prefix"), since=start)
