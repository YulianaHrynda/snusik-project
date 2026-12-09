import argparse
import gzip
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ask_prozorro.client import BASE_URL, ProzorroClient, strip_personal

KYIV = ZoneInfo("Europe/Kyiv")
PAGE_SIZE = 1000
FIELDS = ",".join(
    [
        "public_modified",
        "dateCreated",
        "tenderID",
        "status",
        "procurementMethod",
        "procurementMethodType",
        "procuringEntity",
        "tenderPeriod",
        "lots",
        "contracts",
    ]
)


def day_bounds(day):
    start = datetime(day.year, day.month, day.day, tzinfo=KYIV)
    following = day + timedelta(days=1)
    end = datetime(following.year, following.month, following.day, tzinfo=KYIV)
    return start.timestamp(), end.timestamp()


def iter_day(client, day):
    start, end = day_bounds(day)
    url = f"{BASE_URL}/tenders?limit={PAGE_SIZE}&opt_fields={FIELDS}&offset={int(start)}"
    while True:
        page = client.get_json(url)
        rows = page["data"]
        for row in rows:
            if row["public_modified"] >= end:
                return
            if row["public_modified"] >= start:
                yield strip_personal(row)
        if not rows:
            return
        url = page["next_page"]["uri"]


def fetch_day(client, day, out_dir):
    target = Path(out_dir) / f"modified_date={day.isoformat()}" / "part.jsonl.gz"
    if target.exists():
        return day, None
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name("_part.tmp")
    count = 0
    with gzip.open(partial, "wt", encoding="utf-8", compresslevel=6) as handle:
        for row in iter_day(client, day):
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    os.replace(partial, target)
    return day, count


def run(start, end, out_dir, workers=6, max_rps=6.0):
    client = ProzorroClient(max_rps=max_rps)
    days = [start + timedelta(days=i) for i in range((end - start).days)]
    failed = []
    total = 0
    with ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(fetch_day, client, d, out_dir): d for d in reversed(days)}
        for done, future in enumerate(as_completed(futures), 1):
            day = futures[future]
            try:
                _, count = future.result()
                total += count or 0
                print(f"{done}/{len(days)} {day} rows={count} total={total}", flush=True)
            except Exception as error:
                failed.append(day)
                print(f"{done}/{len(days)} {day} FAILED {error!r}", flush=True)
    if failed:
        raise SystemExit(f"{len(failed)} days failed: {sorted(failed)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--max-rps", type=float, default=6.0)
    args = parser.parse_args()
    run(args.start, args.end, args.out, args.workers, args.max_rps)


if __name__ == "__main__":
    main()
