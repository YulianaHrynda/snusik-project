import threading
import time

import requests


class ModelClient:
    def __init__(self, workspace, min_interval=0.0, retries=5, timeout=90):
        self.workspace = workspace
        self.min_interval = min_interval
        self.retries = retries
        self.timeout = timeout
        self._lock = threading.Lock()
        self._next_slot = 0.0

    def _wait(self):
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self.min_interval
        time.sleep(max(0.0, slot - now))

    def _post(self, model, body):
        config = self.workspace.config
        return requests.post(
            f"{config.host.rstrip('/')}/serving-endpoints/{model}/invocations",
            headers=config.authenticate(),
            json=body,
            timeout=self.timeout,
        )

    def invoke(self, models, body):
        failure = None
        for attempt in range(self.retries):
            pause = 2**attempt
            for model in models:
                self._wait()
                try:
                    response = self._post(model, body)
                except requests.RequestException as error:
                    failure = repr(error)
                    continue
                if response.ok:
                    return response.json()
                failure = f"{model}: {response.status_code} {response.text[:300]}"
                if response.status_code == 429:
                    pause = max(pause, min(60, int(response.headers.get("retry-after", 5))))
                elif response.status_code < 500:
                    raise RuntimeError(failure)
            if attempt < self.retries - 1:
                time.sleep(pause)
        raise RuntimeError(f"Model unavailable: {failure}")
