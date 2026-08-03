from fastapi import APIRouter, HTTPException, Query

from cache import cached_call, get_cache, make_cache_key
from config import settings
from external_api import PREDICT_HORIZONS, internal_api_client
from models import EnergyDayAheadRequest, EnergyMonthlyRequest, EnergyWeeklyRequest, PredictRequest

router = APIRouter(prefix="/v1")


# --- Catalog / lookups (long TTL - near-static data) -------------------------

@router.get("/health")
async def health():
    cache = get_cache("health", maxsize=1, ttl=settings.ttl_health)
    return await cached_call(cache, "health", internal_api_client.health)


@router.get("/cities")
async def list_cities():
    cache = get_cache("cities", maxsize=1, ttl=settings.ttl_static_lookup)
    return await cached_call(cache, "cities", internal_api_client.list_cities)


@router.get("/modules")
async def list_modules(
    q: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    cache = get_cache("modules", maxsize=256, ttl=settings.ttl_static_lookup)
    key = make_cache_key("modules", q=q, limit=limit, offset=offset)
    return await cached_call(cache, key, lambda: internal_api_client.list_modules(q, limit, offset))


@router.get("/inverters")
async def list_inverters(
    q: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    cache = get_cache("inverters", maxsize=256, ttl=settings.ttl_static_lookup)
    key = make_cache_key("inverters", q=q, limit=limit, offset=offset)
    return await cached_call(cache, key, lambda: internal_api_client.list_inverters(q, limit, offset))


@router.get("/systems")
async def list_systems():
    cache = get_cache("systems", maxsize=1, ttl=settings.ttl_static_lookup)
    return await cached_call(cache, "systems", internal_api_client.list_systems)


# --- Forecast (shorter TTL - depends on NWP inputs) --------------------------

@router.get("/forecast/dayahead")
async def forecast_dayahead(city: str, date: str | None = None):
    cache = get_cache("forecast_dayahead", maxsize=512, ttl=settings.ttl_forecast)
    key = make_cache_key("forecast_dayahead", city=city, date=date)
    return await cached_call(cache, key, lambda: internal_api_client.forecast_dayahead(city, date))


@router.get("/forecast/weekly")
async def forecast_weekly(city: str):
    cache = get_cache("forecast_weekly", maxsize=256, ttl=settings.ttl_forecast)
    key = make_cache_key("forecast_weekly", city=city)
    return await cached_call(cache, key, lambda: internal_api_client.forecast_weekly(city))


@router.get("/forecast/monthly")
async def forecast_monthly(city: str, month: int = Query(..., ge=1, le=12)):
    cache = get_cache("forecast_monthly", maxsize=256, ttl=settings.ttl_forecast)
    key = make_cache_key("forecast_monthly", city=city, month=month)
    return await cached_call(cache, key, lambda: internal_api_client.forecast_monthly(city, month))


# --- Energy (cached: small, stable key space of city/month/system) ----------

@router.post("/energy/day-ahead")
async def energy_dayahead(body: EnergyDayAheadRequest):
    cache = get_cache("energy_dayahead", maxsize=512, ttl=settings.ttl_energy)
    payload = body.model_dump(exclude_none=True)
    key = make_cache_key("energy_dayahead", **body.model_dump())
    return await cached_call(cache, key, lambda: internal_api_client.energy_dayahead(payload))


@router.post("/energy/weekly")
async def energy_weekly(body: EnergyWeeklyRequest):
    cache = get_cache("energy_weekly", maxsize=256, ttl=settings.ttl_energy)
    payload = body.model_dump(exclude_none=True)
    key = make_cache_key("energy_weekly", **body.model_dump())
    return await cached_call(cache, key, lambda: internal_api_client.energy_weekly(payload))


@router.post("/energy/monthly")
async def energy_monthly(body: EnergyMonthlyRequest):
    cache = get_cache("energy_monthly", maxsize=256, ttl=settings.ttl_energy)
    payload = body.model_dump(exclude_none=True)
    key = make_cache_key("energy_monthly", **body.model_dump())
    return await cached_call(cache, key, lambda: internal_api_client.energy_monthly(payload))


# --- Predict (low-level, arbitrary feature rows - not cached) ----------------

@router.post("/predict/{horizon}")
async def predict(horizon: str, body: PredictRequest):
    if horizon not in PREDICT_HORIZONS:
        raise HTTPException(
            status_code=422,
            detail=f"horizon must be one of {sorted(PREDICT_HORIZONS)} (got {horizon!r})",
        )
    if horizon == "weekly" and body.lead is None:
        raise HTTPException(status_code=422, detail="lead is required (1-7) for the weekly horizon")
    return await internal_api_client.predict(horizon, body.model_dump(exclude_none=True))
