import gzip
import json
import random
import threading
import time
import urllib.error
import urllib.request

BASE_URL = "https://public-api.prozorro.gov.ua/api/2.5"
PERSONAL_KEYS = {"contactPoint", "additionalContactPoints", "signerInfo"}
RETRYABLE = {429, 500, 502, 503, 504}


class ProzorroClient:
    def __init__(self, max_rps=12.0, retries=8, timeout=90):
        self.interval = 1.0 / max_rps
        self.retries = retries
        self.timeout = timeout
        self._lock = threading.Lock()
        self._next_slot = 0.0

    def _wait(self):
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self.interval
        time.sleep(max(0.0, slot - now))

    def _pause_all(self, seconds):
        with self._lock:
            self._next_slot = max(self._next_slot, time.monotonic() + seconds)

    def get_json(self, url):
        last_error = None
        for attempt in range(self.retries):
            self._wait()
            request = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = response.read()
                    if response.headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                return json.loads(body)
            except urllib.error.HTTPError as error:
                if error.code not in RETRYABLE:
                    raise
                last_error = error
                if error.code == 429:
                    self._pause_all(min(30, 2 ** attempt))
            except (OSError, EOFError, ValueError) as error:
                last_error = error
            time.sleep(min(60, 2 ** attempt) + random.random())
        raise RuntimeError(f"Giving up on {url}") from last_error


def strip_personal(node):
    if isinstance(node, dict):
        return {k: strip_personal(v) for k, v in node.items() if k not in PERSONAL_KEYS}
    if isinstance(node, list):
        return [strip_personal(v) for v in node]
    return node
