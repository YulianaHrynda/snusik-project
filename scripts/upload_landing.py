import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from databricks.sdk import WorkspaceClient


def upload(client, volume, source, path):
    day = path.parent.name
    folder = f"{volume}/{source}/{day}"
    client.files.create_directory(folder)
    with path.open("rb") as handle:
        client.files.upload(f"{folder}/part.jsonl.gz", handle, overwrite=True)
    return source, day


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", default="workspace")
    parser.add_argument("--prefix", default="prozorro")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    client = WorkspaceClient()
    volume = f"/Volumes/{args.catalog}/{args.prefix}_bronze/landing"
    state = Path("data/uploaded")
    state.mkdir(parents=True, exist_ok=True)
    pending = []
    for source in ("feed", "details"):
        log = state / f"{source}.txt"
        done = set(log.read_text().split()) if log.exists() else set()
        files = sorted(Path("data", source).glob("modified_date=*/part.jsonl.gz"))
        pending += [(source, f) for f in files if f.parent.name not in done]
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(upload, client, volume, s, f) for s, f in pending]
        for future in as_completed(futures):
            source, day = future.result()
            with (state / f"{source}.txt").open("a") as handle:
                handle.write(day + "\n")
    print(f"uploaded {len(pending)} files")


if __name__ == "__main__":
    main()
