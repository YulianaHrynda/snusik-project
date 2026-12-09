#!/usr/bin/env bash
set -euo pipefail
catalog="${1:-workspace}"
prefix="${2:-prozorro}"
volume="dbfs:/Volumes/${catalog}/${prefix}_bronze/landing"
mkdir -p data/uploaded
for source in feed details; do
  touch "data/uploaded/${source}.txt"
  for file in data/"${source}"/modified_date=*/part.jsonl.gz; do
    day="$(basename "$(dirname "$file")")"
    grep -qx "$day" "data/uploaded/${source}.txt" && continue
    databricks fs mkdir "${volume}/${source}/${day}" </dev/null
    databricks fs cp --overwrite "$file" "${volume}/${source}/${day}/part.jsonl.gz" </dev/null
    echo "$day" >> "data/uploaded/${source}.txt"
  done
done
wc -l data/uploaded/*.txt
