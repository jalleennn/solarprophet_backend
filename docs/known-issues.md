# Known Issues & Limitations

## Spec/reality drift: `/v1/forecast/dayahead` vs `/v1/forecast/day-ahead`

The OpenAPI spec used to design this proxy documents the path as
`/v1/forecast/dayahead` (no hyphen). During smoke testing against the actual running
internal API, that path 404'd. Fetching the live service's own `/openapi.json` showed
it actually serves `/v1/forecast/day-ahead` (hyphenated) — consistent with the hyphen
already used in `/v1/energy/day-ahead`.

**Fixed** in `external_api.py`: `forecast_dayahead()` now calls `/v1/forecast/day-ahead`
internally. The proxy's own route name (`/v1/forecast/dayahead`, no hyphen, in
`routes.py`) was left as-is to match the originally-provided spec and the naming of
the corresponding Python method — only the internal call target changed. If the
internal API's spec is regenerated/updated in the future, re-check all paths (a quick
diff of `curl $INTERNAL_API_BASE_URL/openapi.json` against `docs/api-reference.md` is
enough) rather than assuming this was the only drift.

## Cache stampede on concurrent cold-cache requests

`cached_call` in `cache.py` does a check-then-set with no lock, so two requests
arriving simultaneously for the same not-yet-cached key can both miss and both call
the internal API. Documented as an accepted tradeoff in [caching.md](caching.md) —
not worth an `asyncio.Lock`-per-key at this proxy's expected scale.

## CORS wildcard + credentials

`CORS_ALLOW_ORIGINS` defaults to `*`, paired with `allow_credentials=False` in
`main.py` (the CORS spec disallows combining a wildcard origin with credentials). If a
frontend needs cookies/auth headers via CORS, this needs an explicit origin list and
`allow_credentials=True`, not just an env var change — see
[configuration.md](configuration.md).

## No cache invalidation

Caching is pure TTL expiry — there's no invalidation mechanism, because there are no
mutation endpoints on this proxy to trigger one from. If the internal API's catalog
data (modules/inverters/systems) changes and needs to be reflected sooner than the
1-hour TTL, either lower `TTL_STATIC_LOOKUP` or restart the process (caches are
in-memory and process-local, not persisted).

## Resilience path only tested against mocks, not a real outage

The internal API was live and reachable throughout development, so retry/timeout
behavior was verified via `respx`-mocked unit tests (`tests/test_external_api.py`),
not by actually killing the live service mid-request. See
[testing.md](testing.md#whats-not-covered-verified-manually-instead).
