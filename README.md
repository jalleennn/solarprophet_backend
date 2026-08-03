# Frontend-Facing Backend

Proxy/gateway in front of the internal Ghana Solar Forecast Inference API. Mirrors every
`/v1/...` endpoint of the internal API, adding an in-memory TTL cache, retry/backoff on
transient upstream failures, and local request validation.

This is currently a **stateless proxy** — no database, no auth, no persistence. See
[docs/solarprophet-alignment.md](docs/solarprophet-alignment.md) for what's deliberately
deferred (saved locations, versioned configs, regional comparison, etc.) and why.

## Run

Requires [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run uvicorn main:app --reload --port 8080
```

`uv sync` creates `.venv` and installs both runtime and dev dependencies (from
`pyproject.toml` / `uv.lock`) in one step — no separate dev-requirements install needed.

The internal ML API is expected at `INTERNAL_API_BASE_URL` (default `http://127.0.0.1:8000`).

## Configuration (env vars)

| Variable | Default | Purpose |
|---|---|---|
| `INTERNAL_API_BASE_URL` | `http://127.0.0.1:8000` | Base URL of the internal inference API |
| `REQUEST_TIMEOUT_SECONDS` | `10.0` | Overall per-request timeout |
| `CONNECT_TIMEOUT_SECONDS` | `3.0` | Connect timeout |
| `RETRY_MAX_ATTEMPTS` | `3` | Max attempts on connection errors / 5xx |
| `RETRY_BASE_DELAY_SECONDS` | `0.25` | Backoff base delay (exponential, capped) |
| `RETRY_MAX_DELAY_SECONDS` | `2.0` | Backoff delay cap |
| `TTL_STATIC_LOOKUP` | `3600` | Cache TTL for cities/modules/inverters/systems |
| `TTL_FORECAST` | `300` | Cache TTL for forecast endpoints |
| `TTL_ENERGY` | `300` | Cache TTL for energy endpoints |
| `TTL_HEALTH` | `5` | Cache TTL for the health check |
| `CORS_ALLOW_ORIGINS` | `*` | Comma-separated allowed origins |

## Tests

```
uv run pytest tests -v
```

## Documentation

See [docs/](docs/README.md) for the full breakdown: architecture and request flow,
the complete API reference (every endpoint, request models, captured sample
responses), the caching and resilience/retry strategies, the test suite, and known
issues/limitations.

## Project layout

```
main.py            # FastAPI app: lifespan, CORS, router include, exception handlers
config.py           # Settings — all tunables read from environment variables
external_api.py     # InternalAPIClient — httpx wrapper with retry/backoff
models.py             # Pydantic request models mirroring the internal API's schemas
cache.py               # TTL cache wrapper + cached_call() helper
exceptions.py          # Typed exception hierarchy + error handlers
routes.py               # All /v1 proxy endpoints
pyproject.toml           # Dependencies (uv) + pytest config
tests/                     # Cache and retry/backoff unit tests
docs/                       # Full documentation (see above)
```
