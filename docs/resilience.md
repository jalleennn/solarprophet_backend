# Resilience

Implemented in `external_api.py` (`InternalAPIClient._request`) and `exceptions.py`.

## Retry / backoff policy

- **Retryable**: connection errors (`httpx.ConnectError`, `ConnectTimeout`,
  `ReadTimeout`, `PoolTimeout`) and HTTP `500`/`502`/`503`/`504`.
- **Not retryable**: any other 4xx, including `422` — retrying a validation failure
  can't succeed, so it's raised immediately without consuming a retry attempt.
- **Max attempts**: 3 (`RETRY_MAX_ATTEMPTS`), including the first try.
- **Backoff**: exponential — `min(base_delay * 2^(attempt-1), max_delay)`, i.e. with
  defaults: ~0.25s, then ~0.5s (capped at 2.0s). No jitter — not worth it for a single
  proxy process at this traffic scale; would be the first addition if this becomes
  higher-throughput or runs as multiple replicas.

## Exception hierarchy → HTTP status mapping (`exceptions.py`)

```
ProxyError (base)
├── UpstreamTimeoutError        -> 504 Gateway Timeout
├── UpstreamUnavailableError    -> 503 Service Unavailable
├── UpstreamHTTPError           -> passthrough status if < 500, else 502 Bad Gateway
└── UpstreamValidationError     -> 502 Bad Gateway
```

- `UpstreamTimeoutError` — raised when retries are exhausted on `ConnectTimeout`/`ReadTimeout`.
- `UpstreamUnavailableError` — raised when retries are exhausted on other connection
  errors, or when a retryable 5xx never recovers within `RETRY_MAX_ATTEMPTS`.
- `UpstreamHTTPError(status_code, body)` — any non-422 4xx/5xx from the internal API.
  4xx is passed through as-is (the client's own request was presumably bad); an
  unretried 5xx (e.g. `501`, which isn't in the retryable set) maps to `502` rather
  than passing through, since a raw internal-service error code shouldn't leak as-is.
- `UpstreamValidationError` — the internal API returned `422`. This is treated as
  `502`, **not** `422`, because if the proxy's own local Pydantic models
  (`models.py`) let a request through, a `422` from upstream means the local model has
  drifted from the internal API's real validation rules — a proxy bug, not the
  client's fault.

Local Pydantic validation failures (caught before any network call, via FastAPI's
normal request-body/query validation) are **not** touched by any of the above — they
keep FastAPI's default `RequestValidationError` → `422` behavior with its standard
`{"detail": [...]}` shape, same as the internal API's own error format.

## Client lifecycle

`InternalAPIClient` wraps one long-lived `httpx.AsyncClient`, started in FastAPI's
`lifespan` context manager on app startup and closed on shutdown — not recreated per
request, so the connection pool is reused.
