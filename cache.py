import hashlib
import json
from typing import Awaitable, Callable, TypeVar

from cachetools import TTLCache

T = TypeVar("T")

_cache_store: dict[str, TTLCache] = {}


def get_cache(name: str, maxsize: int, ttl: int) -> TTLCache:
    if name not in _cache_store:
        _cache_store[name] = TTLCache(maxsize=maxsize, ttl=ttl)
    return _cache_store[name]


def make_cache_key(endpoint: str, **params) -> str:
    normalized = json.dumps(params, sort_keys=True, default=str)
    digest = hashlib.sha256(normalized.encode()).hexdigest()[:16]
    return f"{endpoint}:{digest}"


async def cached_call(cache: TTLCache, key: str, coro_fn: Callable[[], Awaitable[T]]) -> T:
    """Return the cached value for `key`, or call `coro_fn` on a miss and cache its result.

    Not atomic across concurrent awaits: two simultaneous requests for the same
    cold key can both miss and both call upstream. Acceptable at this proxy's scale.
    """
    if key in cache:
        return cache[key]
    result = await coro_fn()
    cache[key] = result
    return result
