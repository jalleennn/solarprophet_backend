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
| POST | `/v1/predict/{horizon}` | path `horizon`, `PredictRequest` body | **No** |

> Note: the proxy's own route is named `/v1/forecast/dayahead` for readability in
> `routes.py`, but the request it forwards internally goes to
> `/v1/forecast/day-ahead` (hyphenated) — see [known-issues.md](known-issues.md) for
> why the hyphen matters.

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
