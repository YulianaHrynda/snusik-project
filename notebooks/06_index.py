# Databricks notebook source
# MAGIC %pip install -q onnxruntime==1.32.0 tokenizers==0.23.3

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import os
import sys
import time

import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service.vectorsearch import (
    DeltaSyncVectorIndexSpecRequest,
    EmbeddingVectorColumn,
    PipelineType,
    VectorIndexType,
)

sys.path.insert(0, os.path.abspath("../src"))

from ask_prozorro.embedding import DIMENSION, Embedder, download_model

for name in ("catalog", "prefix"):
    dbutils.widgets.text(name, "")
gold = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('prefix')}_gold"
index_name = f"{gold}.search_vectors_index"
COLUMNS = "tender_id, tender_code, title, buyer_name, cpv_code, cpv_name, created_year, expected_value_uah, content, content_hash"

# COMMAND ----------

spark.sql(f"CREATE VOLUME IF NOT EXISTS {gold}.models")
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {gold}.search_vectors (
  tender_id STRING NOT NULL, tender_code STRING, title STRING, buyer_name STRING, cpv_code STRING, cpv_name STRING,
  created_year INT, expected_value_uah DOUBLE, content STRING, content_hash STRING, embedding ARRAY<FLOAT>
) TBLPROPERTIES (delta.enableChangeDataFeed = true)
""")
volume = "/Volumes/" + gold.replace(".", "/") + "/models"
print(download_model(volume))
embedder = Embedder(volume)

# COMMAND ----------

spark.sql(f"DELETE FROM {gold}.search_vectors v WHERE NOT EXISTS (SELECT 1 FROM {gold}.search_docs d WHERE d.tender_id = v.tender_id)")
pending = spark.sql(f"""
SELECT {COLUMNS} FROM {gold}.search_docs d
WHERE NOT EXISTS (SELECT 1 FROM {gold}.search_vectors v WHERE v.tender_id = d.tender_id AND v.content_hash = d.content_hash)
""").toPandas()
schema = spark.table(f"{gold}.search_vectors").schema
started = time.time()
for start in range(0, len(pending), 10000):
    chunk = pending.iloc[start : start + 10000].copy()
    chunk["embedding"] = [v.tolist() for v in embedder.passages(chunk["content"].tolist())]
    records = chunk.astype(object).where(pd.notna(chunk), None).to_dict("records")
    spark.createDataFrame(records, schema).createOrReplaceTempView("embedded")
    spark.sql(f"""
    MERGE INTO {gold}.search_vectors v USING embedded e ON v.tender_id = e.tender_id
    WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *
    """)
    print(start + len(chunk), "of", len(pending), round(time.time() - started), "s")

# COMMAND ----------

client = WorkspaceClient()
try:
    client.vector_search_indexes.get_index(index_name)
    client.vector_search_indexes.sync_index(index_name)
except NotFound:
    client.vector_search_indexes.create_index(
        name=index_name,
        endpoint_name="ask-prozorro",
        primary_key="tender_id",
        index_type=VectorIndexType.DELTA_SYNC,
        delta_sync_index_spec=DeltaSyncVectorIndexSpecRequest(
            source_table=f"{gold}.search_vectors",
            pipeline_type=PipelineType.TRIGGERED,
            embedding_vector_columns=[EmbeddingVectorColumn(name="embedding", embedding_dimension=DIMENSION)],
        ),
    )

# COMMAND ----------

expected = spark.table(f"{gold}.search_vectors").count()
for _ in range(160):
    status = client.vector_search_indexes.get_index(index_name).status
    if status.ready and status.indexed_row_count == expected:
        break
    time.sleep(15)
else:
    raise TimeoutError(f"Index has {status.indexed_row_count} of {expected} rows")
print(status.indexed_row_count, "rows indexed")
