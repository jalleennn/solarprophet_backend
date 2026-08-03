# Caching

Implemented in `cache.py` using `cachetools.TTLCache` — one instance per endpoint (not
one shared cache), so a burst of forecast churn can't evict the cities/modules/systems
entries and vice versa.

## Cache key generation

```python
make_cache_key(endpoint, **params)
# -> f"{endpoint}:{sha256(sorted_json(params))[:16]}"
```

Params are JSON-serialized with sorted keys before hashing, so key generation is
order-independent (`make_cache_key("x", a=1, b=2) == make_cache_key("x", b=2, a=1)`)
and unambiguous (`date=None` vs. a real date string produce different keys).

## `cached_call`

```python
async def cached_call(cache, key, coro_fn):
    if key in cache:
        return cache[key]
    result = await coro_fn()
    cache[key] = result
    return result
```

Check-then-set on a miss. **Known limitation**: this is not atomic across concurrent
`await` points — two simultaneous requests for the same cold key can both miss and
both call the internal API (a "cache stampede"). Acceptable at this proxy's expected
scale; if it becomes a real problem, upgrade to a `dict[str, asyncio.Lock]` keyed by
cache key rather than building that preemptively.

## TTL per endpoint class

| Class | Endpoints | TTL | Why |
|---|---|---|---|
| Static lookup | `/v1/cities`, `/v1/modules`, `/v1/inverters`, `/v1/systems` | 1 hour | Near-static catalog data, changes rarely if ever during proxy uptime |
| Forecast | `/v1/forecast/dayahead`, `/v1/forecast/weekly`, `/v1/forecast/monthly` | 5 min | Depends on NWP inputs that refresh periodically; expensive ML calls, so worth a short cache window |
| Energy | `/v1/energy/day-ahead`, `/v1/energy/weekly`, `/v1/energy/monthly` | 5 min | Same reasoning as forecast — derived from the same underlying data |
| Health | `/v1/health` | 5 sec | Barely cached — its purpose is liveness, but a few seconds avoids hammering it under load |

## Why `POST /v1/energy/*` is cached but `POST /v1/predict/{horizon}` is not

Both are POST endpoints, but they're treated differently:

- **`/v1/energy/*`** has a small, stable, hashable key space — `city`, `month`,
  `system` (a preset name string, or a small inline `System` object). The same inputs
  within the TTL window produce the same derived energy figure, so caching is safe and
  valuable.
- **`/v1/predict/{horizon}`** takes an arbitrary `rows: list[dict]` payload — every
  call's feature rows are expected to differ (that's the whole point of the low-level
  endpoint: caller-assembled data). Hashing potentially large row lists on every call
  is wasted work for a cache-hit rate that's near zero in practice, so it's excluded
  entirely rather than cached speculatively. If a future need for idempotent replay
  arises, add an explicit opt-in (`cache: bool = False` query param) then — it wasn't
  built preemptively here.
