# Architecture

## Purpose

The internal Ghana Solar Forecast Inference API is an ML pipeline service (forecasting,
energy-yield estimation, and low-level prediction endpoints for a solar-PV modeling
system). This backend sits between frontend clients and that internal API. It is
currently a **pure proxy**: it does not make any routing decisions about which internal
endpoint to call or when — every internal endpoint gets a matching proxy endpoint, and
the request is simply forwarded. What it adds beyond passthrough:

1. **Caching** — an in-memory TTL cache to avoid redundant, possibly-expensive calls
   into the ML pipeline.
2. **Resilience** — timeouts and retry/backoff so a slow or temporarily-down internal
   API doesn't hang or crash the proxy; failures come back as clean, typed HTTP errors.
3. **Data parsing** — local Pydantic validation of client requests against the internal
   API's known request schemas, so malformed input is rejected immediately without a
   network round-trip.

## File structure

```
backend-project/
├── main.py            # FastAPI app: lifespan, CORS, router include, exception handlers, uvicorn entrypoint
├── config.py           # Settings — all tunables read from environment variables
├── external_api.py     # InternalAPIClient — httpx.AsyncClient wrapper with retry/backoff
├── models.py             # Pydantic request models mirroring the internal API's schemas
├── cache.py               # TTLCache wrapper, cache-key builder, cached_call() helper
├── exceptions.py          # Typed exception hierarchy + JSONResponse handlers
├── routes.py               # Single APIRouter with all 11 proxy endpoints
├── requirements.txt        # Runtime dependencies
├── requirements-dev.txt    # + pytest, pytest-asyncio, respx (test-only)
├── pytest.ini               # asyncio_mode = auto
├── tests/
│   ├── test_cache.py         # Cache hit/miss/TTL/key-generation logic
│   └── test_external_api.py  # Retry/backoff/error-mapping behavior (respx-mocked)
└── docs/                      # This documentation
```

This is intentionally flat — 11 endpoints and no database/auth doesn't justify an
`app/` package or a `routers/` subpackage split by resource. If the surface area grows
materially, `routes.py` is the first candidate to split.

## Request flow

```
Client
  │  HTTP request to proxy (e.g. GET /v1/forecast/dayahead?city=accra)
  ▼
routes.py           — FastAPI parses/validates path & query params (or the Pydantic
                       body model for POST routes); a malformed request 422s here,
                       before any network call is made.
  │
  ▼
cache.py            — cached_call() checks the endpoint's TTLCache for this exact
                       set of params (via make_cache_key). Cache hit → return
                       immediately, skip external_api.py entirely.
  │  (cache miss)
  ▼
external_api.py     — InternalAPIClient._request() calls the real internal API
                       over a long-lived httpx.AsyncClient, retrying transient
                       failures with exponential backoff.
  │
  ▼
Internal ML API (Ghana Solar Forecast Inference API)
  │
  ▼
external_api.py     — response.json() parsed; raises a typed UpstreamXxxError on
                       any failure (non-JSON body, 4xx/5xx, timeout, connection
                       failure) instead of leaking raw httpx exceptions.
  │
  ▼
main.py             — exception handlers translate UpstreamXxxError → a clean
                       JSON error response with an appropriate HTTP status.
  │
  ▼
Client
```

## Key design decisions

- **`/v1` prefix kept, paths mirror the internal API 1:1.** Zero translation cost for
  anything already built against the internal API's own OpenAPI spec, and avoids
  ambiguity if both services are reachable during development. See
  [api-reference.md](api-reference.md).
- **No smart routing logic.** Explicitly out of scope for this iteration: no
  live-vs-cache fallback branching, no auto-selecting between the high-level
  forecast/energy endpoints and the low-level `/v1/predict/{horizon}` endpoint, no
  horizon auto-detection from a date range. The backend exposes a route for
  everything and lets the caller decide.
- **`httpx` over `requests`.** Needed an async-native client to keep the proxy
  non-blocking under FastAPI's async model.
- **`cachetools.TTLCache` over a hand-rolled cache.** Pure Python, zero further
  dependencies, well-tested — not worth avoiding as a dependency for a solved
  problem this small.
- **Hand-rolled retry/backoff over `tenacity`/`backoff`.** The retry logic is ~15
  lines; a dependency wasn't worth it at this scale.
- **Long-lived `httpx.AsyncClient`, not one per request.** Created in FastAPI's
  `lifespan` startup hook and closed on shutdown, so the connection pool is reused
  across requests.
- **`POST /v1/predict/{horizon}` is never cached**, while `POST /v1/energy/*` *is*
  cached despite also being POST — see [caching.md](caching.md) for why.
