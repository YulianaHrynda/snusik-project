#!/usr/bin/env bash
set -uo pipefail
export PYTHONPATH=src
while true; do
  feed_running=$(pgrep -fc '[a]sk_prozorro.feed --start')
  python3 -m ask_prozorro.details --feed data/feed --out data/details --workers 14 --max-rps 15 >> data/details.log 2>&1
  status=$?
  if [ "$feed_running" -eq 0 ] && [ "$status" -eq 0 ]; then break; fi
  sleep 20
done
