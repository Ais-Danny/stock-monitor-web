from __future__ import annotations

import threading
import time

import pytest

from backend.services.cache import TTLCache


def test_cache_single_flight_and_ttl():
    cache = TTLCache(maxsize=10)
    calls = {"n": 0}

    def load():
        calls["n"] += 1
        time.sleep(0.05)
        return ["v"]

    results = []
    threads = [
        threading.Thread(target=lambda: results.append(cache.get_or_load("k", 0.2, load)))
        for _ in range(20)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert calls["n"] == 1
    assert all(result.value == ["v"] for result in results)

    time.sleep(0.25)
    result = cache.get_or_load("k", 0.2, load)
    assert calls["n"] == 2
    assert result.status == "MISS"


def test_cache_stale_fallback():
    cache = TTLCache(maxsize=10)
    cache.get_or_load("k", 0.1, lambda: ["old"])
    time.sleep(0.12)

    def fail():
        raise RuntimeError("upstream down")

    result = cache.get_or_load("k", 0.1, fail)
    assert result.status == "STALE"
    assert result.value == ["old"]


def test_cache_raises_without_stale():
    cache = TTLCache(maxsize=10)

    with pytest.raises(RuntimeError):
        cache.get_or_load("missing", 1, lambda: (_ for _ in ()).throw(RuntimeError("x")))
