# API Reference

All routes are mounted under the `/v1` prefix (`routes.py`), mirroring the internal
API's own paths. Response bodies are passed through as opaque JSON — the internal
API's own spec doesn't type success responses beyond `{}`, so this proxy does not
attempt deep response-schema validation, only confirms the body is valid JSON.

| Method | Path | Params / Body | Cached? |
|---|---|---|---|
| GET | `/v1/health` | — | Yes, 5s TTL |
| GET | `/v1/cities` | — | Yes, 1h TTL |
| GET | `/v1/modules` | `q?`, `limit` (1-500, default 50), `offset` (default 0) | Yes, 1h TTL |
| GET | `/v1/inverters` | `q?`, `limit` (1-500, default 50), `offset` (default 0) | Yes, 1h TTL |
| GET | `/v1/systems` | — | Yes, 1h TTL |
| GET | `/v1/forecast/dayahead` | `city` (required), `date?` | Yes, 5min TTL |
| GET | `/v1/forecast/weekly` | `city` (required) | Yes, 5min TTL |
| GET | `/v1/forecast/monthly` | `city` (required), `month` (1-12, required) | Yes, 5min TTL |
| POST | `/v1/energy/day-ahead` | `EnergyDayAheadRequest` body | Yes, 5min TTL |
| POST | `/v1/energy/weekly` | `EnergyWeeklyRequest` body | Yes, 5min TTL |
| POST | `/v1/energy/monthly` | `EnergyMonthlyRequest` body | Yes, 5min TTL |
| POST | `/v1/predict/{horizon}` | path `horizon` (must be `day-ahead` or `weekly`), `PredictRequest` body | **No** |

> Note: the proxy's own route is named `/v1/forecast/dayahead` for readability in
> `routes.py`, but the request it forwards internally goes to
> `/v1/forecast/day-ahead` (hyphenated) — see [known-issues.md](known-issues.md) for
> why the hyphen matters.
>
> `/v1/predict/{horizon}` only accepts the literal `day-ahead` or `weekly` — confirmed
> live against the internal API (`dayahead` and `monthly` both 422 with
> `{"code": "bad_horizon"}`). `routes.py` validates this locally against
> `external_api.PREDICT_HORIZONS` before making any network call.

## Request models (`models.py`)

### `System` (inline PV-system spec — alternative to a preset name)

| Field | Type | Default |
|---|---|---|
| `model` | str | `"cec"` |
| `surface_tilt` | float | `6.0` |
| `surface_azimuth` | float | `180.0` |
| `tracking` | bool | `False` |
| `module` | str \| null | `null` |
| `inverter` | str \| null | `null` |
| `modules_per_string` | int | `1` |
| `strings_per_inverter` | int | `1` |
| `dc_capacity_kw` | float \| null | `null` |
| `gamma_pdc` | float | `-0.004` |
| `inverter_efficiency` | float | `0.96` |
| `albedo` | float | `0.25` |
| `racking_model` | str | `"open_rack"` |
| `module_type` | str | `"glass_polymer"` |
| `losses_pct` | float | `14.0` |

All models use `extra = "forbid"` — an unknown field in the request body is rejected
with a local 422 rather than being silently dropped or forwarded.

### `EnergyDayAheadRequest`
`city: str` (required), `date: str | None`, `system: str | System = "default_5kw"`

### `EnergyWeeklyRequest`
`city: str` (required), `system: str | System = "default_5kw"`

### `EnergyMonthlyRequest`
`city: str` (required), `month: int` (1-12, required), `system: str | System = "default_5kw"`

### `PredictRequest`
`city: str` (required), `lead: int | None` (1-7), `rows: list[dict]` (required)

Low-level endpoint: caller supplies feature rows, server skips its own live NWP/actuals
fetch. Row shape depends on `horizon`:
- **day-ahead**: each row needs `{time, nwp_<var>..., recent_actuals: {GHI, DNI, DHI}}`. `lead` unused.
- **weekly**: each row needs `{time, nwp_<var>..., encoder: [[GHI, DNI, DHI], ...] (K=7 rows)}`.
  `lead` is **required** (1-7) — enforced in `routes.py` (not the model, since `horizon`
  is a path parameter the model doesn't see): a weekly request with no `lead` gets a
  local 422 before it reaches the internal API.

`rows` stays a loosely-typed `list[dict]` rather than a fully-typed schema, since the
shape genuinely differs by horizon and this is explicitly the "low-level, caller-
assembled payload" endpoint per the internal API's own spec.

## Captured sample responses

Response bodies are untyped in the internal API's own spec (`schema: {}`), so these
are **real samples captured against the live service during manual verification**,
not a guaranteed stable schema — some are truncated (`hourly` arrays cut short for
brevity). See [solarprophet-alignment.md](solarprophet-alignment.md) for how these
inform the open questions in the broader product plan.

### `GET /v1/health`
```json
{"status":"ok","artifacts":"2026-08-03","versions":{"sklearn":"1.9.0","numpy":"2.5.1","pandas":"3.0.3","torch":"2.13.0+cpu"},"architectures":{"dayahead":"rf_lag_nwp","weekly":"gru_gapped_stage9","monthly":"climatology"},"cities":16}
```
Exposes per-horizon model architecture and library versions. `architectures.monthly
= "climatology"` is the strongest signal that monthly output doesn't vary by year.

### `GET /v1/cities` (excerpt)
```json
{"cities":[{"city":"accra","lat":5.61,"lon":-0.18,"alt":55.0},{"city":"bolgatanga","lat":10.77,"lon":-0.86,"alt":181.0}, ...16 total]}
```
Each city includes `lat`/`lon`/`alt` — enough for a nearest-city haversine calculation
without any external geocoding lookup.

### `GET /v1/systems`
```json
{"systems":[{"name":"default_5kw","model":"cec","module":"REC Solar REC740AA Pro XL","inverter":"ABB: PVI-5000-OUTD-US-Z-M-A [277V]","surface_tilt":6,"surface_azimuth":180,"modules_per_string":8,"strings_per_inverter":1},{"name":"default_1kw_pvwatts","model":"pvwatts","dc_capacity_kw":1.0,"surface_tilt":6,"surface_azimuth":180}]}
```
Exactly two presets currently exist.

### `GET /v1/forecast/dayahead?city=accra` (truncated)
```json
{"city":"accra","lat":5.61,"horizon":"day-ahead","issued_at":"2026-08-03T21:52:54Z","target_date":"2026-08-04","units":"W/m2","hourly":[{"time":"2026-08-04T07:00:00Z","GHI":51.9,"GHI_p10":21.4,"GHI_p90":124.6,"DNI":148.0,"DNI_p10":50.6,"DNI_p90":302.1,"DHI":34.4,"DHI_p10":0.0,"DHI_p90":59.7}, ...]}
```
Confirms per-hour p10/p90 confidence bands on every irradiance variable.

### `GET /v1/forecast/weekly?city=accra` (truncated)
```json
{"city":"accra","lat":5.61,"horizon":"weekly","issued_at":"2026-08-03T21:52:57Z","units":"W/m2","days":[{"lead_days":1,"date":"2026-08-04","daily_mean_daytime":{"GHI":398.4,"DNI":288.5,"DHI":191.0},"hourly":[...]}, ...]}
```
Per-day structure with a daily mean plus a nested hourly breakdown.

### `POST /v1/energy/day-ahead {"city":"accra"}` (truncated)
```json
{"city":"accra","date":"2026-08-04","system":"default_5kw","units":{"irradiance":"W/m2","power":"W","energy":"kWh"},"hourly":[{"time":"2026-08-04T07:00:00Z","GHI":51.9,"GHI_p10":21.4,"GHI_p90":124.6,"DNI":148.0,"DNI_p10":50.6,"DNI_p90":302.1,"DHI":34.4,"DHI_p10":0.0,"DHI_p90":59.7,"ac_power_w":302.9}, ...]}
```
Per-hour `ac_power_w` alongside the same irradiance/confidence fields as forecast.
No SHAP/explainability keys observed in the captured (truncated) portion.
