# Databricks notebook source
from pyspark.sql import functions as F

for name in ("catalog", "prefix"):
    dbutils.widgets.text(name, "")
bronze = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('prefix')}_bronze"
landing = "/Volumes/" + bronze.replace(".", "/") + "/landing"

# COMMAND ----------

for source in ("feed", "details"):
    (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "text")
        .option("cloudFiles.partitionColumns", "modified_date")
        .option("cloudFiles.schemaHints", "modified_date date")
        .option("cloudFiles.schemaLocation", f"{landing}/_state/{source}/schema")
        .option("pathGlobFilter", "part.jsonl.gz")
        .load(f"{landing}/{source}")
        .select(
            F.col("value").alias("raw"),
            "modified_date",
            F.col("_metadata.file_path").alias("source_file"),
            F.current_timestamp().alias("ingested_at"),
        )
        .writeStream.option("checkpointLocation", f"{landing}/_state/{source}/checkpoint")
        .trigger(availableNow=True)
        .toTable(f"{bronze}.{source}_raw")
        .awaitTermination()
    )
    print(source, spark.table(f"{bronze}.{source}_raw").count())
