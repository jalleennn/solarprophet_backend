# Testing

## Running

```
uv run pytest tests -v
```

`uv sync` (see the top-level [README.md](../README.md)) installs the `dev` dependency
group — `pytest`, `pytest-asyncio`, `respx` — alongside runtime dependencies, so no
separate install step is needed. `[tool.pytest.ini_options]` in `pyproject.toml` sets
`asyncio_mode = "auto"` so async test functions don't need explicit
`@pytest.mark.asyncio` markers (kept anyway in the test files for clarity).

## What's covered

Testing is deliberately narrow: `cache.py` and `external_api.py` are the least
"obviously correct by inspection" parts of this proxy (the actual routing in
`routes.py` is thin glue, verified adequately by manual smoke testing). No tests exist
for `routes.py` itself or for `models.py` (testing "does Pydantic reject `month=13`"
would just be testing the Pydantic library, not this project's code).

### `tests/test_cache.py` — pure logic, no mocking

- Cache hit returns the cached value without recalling the underlying function.
- Cache miss after TTL expiry recalls the function.
- `make_cache_key` is order-independent across kwargs.
- `make_cache_key` distinguishes `None` vs. a real value, and distinguishes endpoints.

### `tests/test_external_api.py` — `respx`-mocked `httpx`

- Retries on connect errors, then succeeds once the mock starts returning 200.
- Retries on `503`, then succeeds.
- Exhausts retries and raises `UpstreamUnavailableError` when failures never recover
  (asserts the call count equals `RETRY_MAX_ATTEMPTS`).
- A `422` response raises `UpstreamValidationError` **without any retry** (asserts
  call count is exactly 1).
- Persistent `ReadTimeout` raises `UpstreamTimeoutError` after retries exhausted.

A `fast_retries` autouse fixture monkeypatches `settings.retry_max_attempts` /
`retry_base_delay_seconds` / `retry_max_delay_seconds` down to fast values so the
retry tests run in milliseconds rather than waiting out real backoff delays.

## What's not covered (verified manually instead)

The live internal API was reachable during development (`127.0.0.1:8000`), so the full
request/response cycle was verified manually against the real service rather than
mocked, including:

- All 11 endpoints round-tripping real data (`/v1/health`, `/v1/cities`,
  `/v1/systems`, `/v1/forecast/dayahead`, `/v1/forecast/weekly`,
  `/v1/energy/day-ahead`).
- Local validation short-circuiting before any network call (`month=13`, and an
  unknown extra field on `EnergyMonthlyRequest`, both 422 locally).
- Route registration, by inspecting the proxy's own generated `/openapi.json`.

**Not manually verified**: a real "internal API goes down mid-session" scenario
(since it stayed up throughout testing) — that resilience path relies solely on the
mocked `test_external_api.py` cases above. If you want to check it against the real
service, point `INTERNAL_API_BASE_URL` at an unreachable host/port and hit any route.
