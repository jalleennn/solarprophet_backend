import asyncio

import pytest
from cachetools import TTLCache

from cache import cached_call, make_cache_key


@pytest.mark.asyncio
async def test_cache_hit_returns_cached_value_without_recalling_fn():
    cache = TTLCache(maxsize=10, ttl=10)
    calls = 0

    async def fn():
        nonlocal calls
        calls += 1
        return "value"

    first = await cached_call(cache, "key", fn)
    second = await cached_call(cache, "key", fn)

    assert first == "value"
    assert second == "value"
    assert calls == 1


@pytest.mark.asyncio
async def test_cache_miss_after_ttl_expiry():
    cache = TTLCache(maxsize=10, ttl=0.05)
    calls = 0

    async def fn():
        nonlocal calls
        calls += 1
        return calls

    first = await cached_call(cache, "key", fn)
    await asyncio.sleep(0.1)
    second = await cached_call(cache, "key", fn)

    assert first == 1
    assert second == 2
    assert calls == 2


def test_make_cache_key_is_order_independent():
    assert make_cache_key("x", a=1, b=2) == make_cache_key("x", b=2, a=1)


def test_make_cache_key_distinguishes_none_vs_different_value():
    assert make_cache_key("forecast", city="Accra", date=None) != make_cache_key(
        "forecast", city="Accra", date="2026-08-03"
    )


def test_make_cache_key_distinguishes_endpoint():
    assert make_cache_key("cities") != make_cache_key("systems")
