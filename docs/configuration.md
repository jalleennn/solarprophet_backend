# Configuration

All settings live in `config.py` as a single `Settings` class reading from environment
variables at import time (module-level `settings` singleton). No `.env` file loading is
wired in — set these in the process environment, or add `python-dotenv` loading
yourself if you want a `.env` file (it's already an installed dependency of
`uvicorn[standard]`, just not invoked anywhere).

| Variable | Default | Meaning |
|---|---|---|
| `INTERNAL_API_BASE_URL` | `http://127.0.0.1:8000` | Base URL of the internal inference API being proxied |
| `REQUEST_TIMEOUT_SECONDS` | `10.0` | Overall per-request timeout passed to `httpx.Timeout` |
| `CONNECT_TIMEOUT_SECONDS` | `3.0` | Connect-phase timeout |
| `RETRY_MAX_ATTEMPTS` | `3` | Max attempts (including the first) on connection errors or retryable 5xx |
| `RETRY_BASE_DELAY_SECONDS` | `0.25` | Backoff base delay; doubles each attempt |
| `RETRY_MAX_DELAY_SECONDS` | `2.0` | Cap on backoff delay |
| `CACHE_MAXSIZE` | `512` | Default max entries (currently informational — see [caching.md](caching.md), each route hardcodes its own maxsize) |
| `TTL_STATIC_LOOKUP` | `3600` | Cache TTL (seconds) for cities/modules/inverters/systems |
| `TTL_FORECAST` | `300` | Cache TTL (seconds) for the three forecast endpoints |
| `TTL_ENERGY` | `300` | Cache TTL (seconds) for the three energy endpoints |
| `TTL_HEALTH` | `5` | Cache TTL (seconds) for `/v1/health` |
| `CORS_ALLOW_ORIGINS` | `*` (comma-separated list) | Origins allowed by `CORSMiddleware` |

## Notes

- `CORS_ALLOW_ORIGINS=*` is paired with `allow_credentials=False` in `main.py` — the
  CORS spec forbids a wildcard origin together with credentials. If a real frontend
  needs cookies/credentials, set an explicit origin list via `CORS_ALLOW_ORIGINS` and
  flip `allow_credentials=True` in `main.py`.
- The proxy listens on port `8080` by default (`main.py`'s `__main__` block), distinct
  from the internal API's `8000`, to avoid a port collision during local development.
