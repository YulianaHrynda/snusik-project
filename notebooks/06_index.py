# Databricks notebook source
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service.vectorsearch import (
    DeltaSyncVectorIndexSpecRequest,
    EmbeddingSourceColumn,
    PipelineType,
    VectorIndexType,
)

for name in ("catalog", "prefix"):
    dbutils.widgets.text(name, "")
gold = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('prefix')}_gold"
index_name = f"{gold}.search_index"
client = WorkspaceClient()

# COMMAND ----------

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
            source_table=f"{gold}.search_docs",
            pipeline_type=PipelineType.TRIGGERED,
            embedding_source_columns=[
                EmbeddingSourceColumn(name="content", embedding_model_endpoint_name="databricks-qwen3-embedding-0-6b")
            ],
        ),
    )

# COMMAND ----------

for _ in range(120):
    status = client.vector_search_indexes.get_index(index_name).status
    if status.ready:
        break
    time.sleep(15)
print(status)
