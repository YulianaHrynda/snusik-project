from types import SimpleNamespace

import pytest

from ask_prozorro import models


def reply(status, body=None, headers=None):
    return SimpleNamespace(ok=status == 200, status_code=status, text="", headers=headers or {}, json=lambda: body)


def client(monkeypatch, replies):
    sleeps = []
    monkeypatch.setattr(models.time, "sleep", sleeps.append)
    instance = models.ModelClient(None, retries=2)
    instance._post = lambda model, body: replies[model].pop(0)
    return instance, sleeps


def test_limit_switches_to_fallback_without_long_wait(monkeypatch):
    instance, sleeps = client(monkeypatch, {"a": [reply(429, headers={"retry-after": "60"})], "b": [reply(200, "ok")]})
    assert instance.invoke(["a", "b"], {}) == "ok"
    assert max(sleeps) < 1


def test_limit_waits_when_no_fallback(monkeypatch):
    instance, sleeps = client(monkeypatch, {"a": [reply(429, headers={"retry-after": "60"}), reply(200, "ok")]})
    assert instance.invoke(["a"], {}) == "ok"
    assert 60 in sleeps


def test_bad_request_is_not_retried(monkeypatch):
    instance, _ = client(monkeypatch, {"a": [reply(400)]})
    with pytest.raises(RuntimeError):
        instance.invoke(["a"], {})
