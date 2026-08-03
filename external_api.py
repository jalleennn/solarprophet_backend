import asyncio

import httpx

from config import settings
from exceptions import (
    UpstreamHTTPError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
    UpstreamValidationError,
)

RETRYABLE_STATUS_CODES = {500, 502, 503, 504}
RETRYABLE_EXCEPTIONS = (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.PoolTimeout)


class InternalAPIClient:
    """Talks to the internal Ghana Solar Forecast Inference API, with timeouts and retry/backoff."""

    def __init__(self, base_url: str | None = None):
        self._base_url = base_url or settings.internal_api_base_url
        self._client: httpx.AsyncClient | None = None

    async def start(self) -> None:
        timeout = httpx.Timeout(
            timeout=settings.request_timeout_seconds,
            connect=settings.connect_timeout_seconds,
        )
        self._client = httpx.AsyncClient(base_url=self._base_url, timeout=timeout)

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @staticmethod
    async def _sleep_backoff(attempt: int) -> None:
        delay = min(settings.retry_base_delay_seconds * (2 ** (attempt - 1)), settings.retry_max_delay_seconds)
        await asyncio.sleep(delay)

    async def _request(
        self, method: str, path: str, *, params: dict | None = None, json: dict | None = None
    ) -> dict:
        assert self._client is not None, "InternalAPIClient not started"

        attempt = 0
        while True:
            attempt += 1
            try:
                response = await self._client.request(method, path, params=params, json=json)
            except RETRYABLE_EXCEPTIONS as exc:
                if attempt >= settings.retry_max_attempts:
                    if isinstance(exc, (httpx.ConnectTimeout, httpx.ReadTimeout)):
                        raise UpstreamTimeoutError(str(exc)) from exc
                    raise UpstreamUnavailableError(str(exc)) from exc
                await self._sleep_backoff(attempt)
                continue

            if response.status_code in RETRYABLE_STATUS_CODES and attempt < settings.retry_max_attempts:
                await self._sleep_backoff(attempt)
                continue

            if response.status_code == 422:
                raise UpstreamValidationError(response.json())
            if response.status_code >= 400:
                raise UpstreamHTTPError(response.status_code, response.text)

            try:
                return response.json()
            except ValueError as exc:
                raise UpstreamHTTPError(502, "non-JSON response from upstream") from exc

    # --- Catalog / lookups -------------------------------------------------

    async def health(self) -> dict:
        return await self._request("GET", "/v1/health")

    async def list_cities(self) -> dict:
        return await self._request("GET", "/v1/cities")

    async def list_modules(self, q: str | None, limit: int, offset: int) -> dict:
        return await self._request("GET", "/v1/modules", params={"q": q, "limit": limit, "offset": offset})

    async def list_inverters(self, q: str | None, limit: int, offset: int) -> dict:
        return await self._request("GET", "/v1/inverters", params={"q": q, "limit": limit, "offset": offset})

    async def list_systems(self) -> dict:
        return await self._request("GET", "/v1/systems")

    # --- Forecast ------------------------------------------------------------

    async def forecast_dayahead(self, city: str, date: str | None) -> dict:
        return await self._request("GET", "/v1/forecast/day-ahead", params={"city": city, "date": date})

    async def forecast_weekly(self, city: str) -> dict:
        return await self._request("GET", "/v1/forecast/weekly", params={"city": city})

    async def forecast_monthly(self, city: str, month: int) -> dict:
        return await self._request("GET", "/v1/forecast/monthly", params={"city": city, "month": month})

    # --- Energy ---------------------------------------------------------------

    async def energy_dayahead(self, body: dict) -> dict:
        return await self._request("POST", "/v1/energy/day-ahead", json=body)

    async def energy_weekly(self, body: dict) -> dict:
        return await self._request("POST", "/v1/energy/weekly", json=body)

    async def energy_monthly(self, body: dict) -> dict:
        return await self._request("POST", "/v1/energy/monthly", json=body)

    # --- Predict --------------------------------------------------------------

    async def predict(self, horizon: str, body: dict) -> dict:
        return await self._request("POST", f"/v1/predict/{horizon}", json=body)


internal_api_client = InternalAPIClient()
