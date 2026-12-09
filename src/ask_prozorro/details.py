import argparse
import gzip
import json
import os
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from ask_prozorro.client import BASE_URL, ProzorroClient, strip_personal

DROP_KEYS = {"documents", "criteria", "contractChangeRationaleTypes", "requirementResponses", "questions"}


def slim(node):
    if isinstance(node, dict):
        return {k: slim(v) for k, v in node.items() if k not in DROP_KEYS}
    if isinstance(node, list):
        return [slim(v) for v in node]
    return node


def is_selected(row, region_prefix):
    region = (row.get("procuringEntity", {}).get("address") or {}).get("region") or ""
    return region.strip().lower().startswith(region_prefix) and row["procurementMethodType"] != "reporting"


def fetch_one(client, tender_id):
    try:
        return slim(strip_personal(client.get_json(f"{BASE_URL}/tenders/{tender_id}")["data"]))
    except urllib.error.HTTPError as error:
        if error.code in (403, 404, 410):
            return None
        raise


def fetch_partition(client, pool, source, out_dir, region_prefix):
    target = Path(out_dir) / source.parent.name / "part.jsonl.gz"
    if target.exists():
        return None
    with gzip.open(source, "rt", encoding="utf-8") as handle:
        ids = [r["id"] for r in map(json.loads, handle) if is_selected(r, region_prefix)]
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name("_part.tmp")
    count = 0
    with gzip.open(partial, "wt", encoding="utf-8") as handle:
        for document in pool.map(lambda i: fetch_one(client, i), ids):
            if document is not None:
                handle.write(json.dumps(document, ensure_ascii=False) + "\n")
                count += 1
    os.replace(partial, target)
    return len(ids), count


def run(feed_dir, out_dir, region_prefix="львівськ", workers=12, max_rps=15.0, since=None, partitions=4):
    client = ProzorroClient(max_rps=max_rps)
    sources = sorted(Path(feed_dir).glob("modified_date=*/part.jsonl.gz"), reverse=True)
    if since:
        sources = [s for s in sources if s.parent.name >= f"modified_date={since.isoformat()}"]
    total = 0
    failed = []
    with ThreadPoolExecutor(workers) as pool, ThreadPoolExecutor(partitions) as outer:
        futures = {outer.submit(fetch_partition, client, pool, s, out_dir, region_prefix): s for s in sources}
        for future in as_completed(futures):
            name = futures[future].parent.name
            try:
                result = future.result()
            except Exception as error:
                failed.append(name)
                print(f"{name} FAILED {error!r}", flush=True)
                continue
            if result:
                total += result[1]
                print(f"{name} selected={result[0]} saved={result[1]} total={total}", flush=True)
    if failed:
        raise SystemExit(f"{len(failed)} partitions failed: {sorted(failed)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--region-prefix", default="львівськ")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--max-rps", type=float, default=15.0)
    args = parser.parse_args()
    run(args.feed, args.out, args.region_prefix, args.workers, args.max_rps)


if __name__ == "__main__":
    main()
