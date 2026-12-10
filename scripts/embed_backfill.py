import argparse
import io
import time

import pyarrow as pa
import pyarrow.parquet as pq
from databricks.sdk import WorkspaceClient

from ask_prozorro.agent import CATALOG, SCHEMA, Agent
from ask_prozorro.embedding import Embedder, download_model

GOLD = f"{CATALOG}.{SCHEMA}"
COLUMNS = ["tender_id", "tender_code", "title", "buyer_name", "cpv_code", "cpv_name", "created_year", "expected_value_uah", "content", "content_hash"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", default="data/model")
    parser.add_argument("--chunk", type=int, default=2000)
    args = parser.parse_args()
    client = WorkspaceClient()
    agent = Agent(client=client)
    download_model(args.model_dir)
    embedder = Embedder(args.model_dir)
    agent.execute(f"CREATE VOLUME IF NOT EXISTS {GOLD}.models")
    folder = f"/Volumes/{CATALOG}/{SCHEMA}/models/backfill"
    client.files.create_directory(folder)
    started, total, last = time.time(), 0, ""
    while True:
        _, rows = agent.execute(
            f"SELECT tender_id, content, content_hash FROM {GOLD}.search_docs d WHERE tender_id > '{last}' AND NOT EXISTS "
            f"(SELECT 1 FROM {GOLD}.search_vectors v WHERE v.tender_id = d.tender_id AND v.content_hash = d.content_hash) "
            f"ORDER BY tender_id LIMIT {args.chunk}"
        )
        if not rows:
            break
        last = rows[-1][0]
        vectors = embedder.passages([r[1] for r in rows])
        table = pa.table(
            {
                "tender_id": [r[0] for r in rows],
                "content_hash": [r[2] for r in rows],
                "embedding": pa.array([v.tolist() for v in vectors], pa.list_(pa.float32())),
            }
        )
        buffer = io.BytesIO()
        pq.write_table(table, buffer)
        buffer.seek(0)
        path = f"{folder}/{last}.parquet"
        client.files.upload(path, buffer, overwrite=True)
        names = ", ".join(COLUMNS)
        agent.execute(
            f"MERGE INTO {GOLD}.search_vectors v USING ("
            f"SELECT {', '.join('d.' + c for c in COLUMNS)}, e.embedding FROM {GOLD}.search_docs d "
            f"JOIN read_files('{path}', format => 'parquet') e ON d.tender_id = e.tender_id AND d.content_hash = e.content_hash"
            f") s ON v.tender_id = s.tender_id WHEN MATCHED THEN UPDATE SET * "
            f"WHEN NOT MATCHED THEN INSERT ({names}, embedding) VALUES ({', '.join('s.' + c for c in COLUMNS)}, s.embedding)"
        )
        client.files.delete(path)
        total += len(rows)
        print(total, round(total / (time.time() - started), 1), "docs/s", flush=True)
    print("done", total)


if __name__ == "__main__":
    main()
