# Alignment with the "SolarProphet Backend System Plan"

A separate planning document ("SolarProphet — Backend System Plan") describes a full
product backend for a frontend app: 8 services (Location, System Configuration,
Forecast Orchestration, Explainability, Regional Comparison, Reporting/Export,
Tariff/Savings, Usage Metering) backed by 4 datastores (Postgres, Redis,
TimescaleDB, S3), plus geocoding, PDF export, versioned configs, and a BFF layer.

That is a product-scale plan, not an incremental change to this repo. **Confirmed
decision**: this repo stays a stateless proxy for now — no database, no Redis, no
auth/user model. This doc records what from that plan applies today, what our own
live testing already answers, and what's deliberately deferred.

## Already correct, no change needed

Cross-checked against `models.py` / `routes.py` / `external_api.py`:

- `System` schema fields/defaults in `models.py` match the plan's table exactly
  (`model="cec"`, `surface_tilt=6.0`, `gamma_pdc=-0.004`, etc.).
- `system` accepts either a preset name string or an inline `System` object on all
  three energy request models (`str | System`).
- `GET /v1/systems` is treated as a plain passthrough catalog, never used for
  validation — matches the plan's correction that it's "not a validation endpoint."
- `forecast/weekly` (city only) and `forecast/monthly` (month, no year) match the
  plan's endpoint reference exactly.

## A correction to the plan document itself

The plan's own endpoint table repeats the original OpenAPI spec's claim that
`/v1/forecast/dayahead` has "no hyphen" (unlike the hyphenated
`/v1/energy/day-ahead`). **This is stale.** Live testing against the running
internal API (see [known-issues.md](known-issues.md)) showed the real path is
`/v1/forecast/day-ahead` — hyphenated, same convention as energy. `external_api.py`
was already corrected accordingly before this plan document was supplied.

The plan's "gotcha to build a constant/lookup around" is good advice in principle —
now formalized as a block of named path constants at the top of `external_api.py`
(`FORECAST_DAYAHEAD_PATH`, `ENERGY_DAYAHEAD_PATH`, etc.) — but its specific claim
about *which* family has the hyphen doesn't hold against the live service.

## `/v1/predict/{horizon}` — confirmed accepted literals

The plan states `/v1/predict` supports "day-ahead + weekly only." This repo verified
the exact accepted path literal directly against the live internal API:

| Request | Result |
|---|---|
| `POST /v1/predict/dayahead` | `422 {"error":{"code":"bad_horizon","message":"horizon must be day-ahead or weekly"}}` |
| `POST /v1/predict/day-ahead` | Accepted (row validation reached) |
| `POST /v1/predict/weekly` | Accepted (row validation reached) |
| `POST /v1/predict/monthly` | `422 {"error":{"code":"bad_horizon",...}}` — confirms no monthly support |

So the correct literal is the hyphenated `"day-ahead"`, **not** `"dayahead"` — this
matters because `/v1/predict/{horizon}` is a single shared path template (unlike
`/v1/forecast` and `/v1/energy`, which are two separately-hardcoded methods), so a
client guessing the wrong literal would previously have gotten a confusing
`502 upstream_validation_error` from this proxy instead of a clear local `422`.
`routes.py` now validates `horizon` against `external_api.PREDICT_HORIZONS =
{"day-ahead", "weekly"}` before making any network call.

## Live-testing findings vs. the plan's "Open Questions" (§6)

Real sample responses were captured against the live internal API this session
(see the updated samples in [api-reference.md](api-reference.md)):

- **Q5 answered** — `GET /v1/health` exposes model/version/architecture info:
  `{"status":"ok","artifacts":"2026-08-03","versions":{...},"architectures":{"dayahead":"rf_lag_nwp","weekly":"gru_gapped_stage9","monthly":"climatology"},"cities":16}`.
- **Q3 likely answered** — `architectures.monthly = "climatology"` strongly implies
  monthly output is climatological (year-independent), consistent with there being
  no year parameter anywhere in the monthly endpoints. Treat as confirmed unless a
  future response contradicts it.
- **Q1 partially answered** — captured samples for `/v1/forecast/dayahead`,
  `/v1/forecast/weekly`, and `/v1/energy/day-ahead` all include an `hourly` array
  with **p10/p90 confidence bands** per variable (e.g. `GHI`, `GHI_p10`, `GHI_p90`).
  Confidence intervals and hourly profiles are confirmed present. No SHAP/explainability
  keys were visible in the captured samples, but those captures were truncated, so
  this doesn't rule SHAP out elsewhere in the full payload.
- **Q2 and Q4 remain open** — nothing in this session's testing touched
  `dc_capacity_kw` vs. `modules_per_string`/`strings_per_inverter` interaction, and no
  past-actuals endpoint exists anywhere in the OpenAPI spec.

## Explicitly deferred (not built in this pass)

Per explicit direction, none of the following are built now. Listed in the plan's own
suggested build order, as the menu for a future "everything up to Explainability" pass:

1. **Location Service** — nearest-city resolution. Note: `GET /v1/cities` already
   returns `lat`/`lon`/`alt` per city (confirmed live), so this reduces to a
   haversine-distance calculation against the already-cached cities list — no
   external geocoding dependency needed for *that* part. Free-text address search
   would still need a third-party geocoding provider (described in the plan as
   frontend-side).
2. **System Configuration Service** — versioned per-site config storage,
   module/inverter catalog mirror (nightly sync), self-validation of module/inverter
   ids before sending an inline `System`.
3. **Forecast Orchestration Service** — persistence per
   `(city, config_version, horizon, date/month)`, Redis-backed caching, scheduled
   pre-warming jobs.
4. **Regional Comparison Service** — multi-city fan-out over the existing
   `/v1/forecast/*` endpoints. Nearly stateless already (no system/config
   dependency) — the cheapest of the four to add later.
5. **Explainability Service** — explicitly blocked in the plan itself until a real
   (untruncated) response sample or the referenced design doc confirms whether SHAP
   data exists and where.
6. Reporting/Export, Tariff/Savings, Usage Metering — lower priority per the plan's
   own build order.

**Advisory for whichever of these gets picked up later**: `cache.py`,
`external_api.py` (retry/backoff), and `exceptions.py` (structured error mapping) are
reusable foundations, not throwaway code. For example, a future Forecast
Orchestration Service's Redis cache would extend the same TTL-per-endpoint-class
strategy already established here, just with `config_version` folded into the cache
key once configs are persisted; the existing `Upstream*` exception hierarchy already
gives a future Usage Metering service a clean 4xx-vs-5xx split to track separately.
