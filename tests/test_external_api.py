import httpx
import pytest
import respx

from config import settings
from exceptions import (
    UpstreamTimeoutError,
    UpstreamUnavailableError,
    UpstreamValidationError,
)
from external_api import InternalAPIClient


@pytest.fixture(autouse=True)
def fast_retries(monkeypatch):
    monkeypatch.setattr(settings, "retry_max_attempts", 3)
    monkeypatch.setattr(settings, "retry_base_delay_seconds", 0.01)
    monkeypatch.setattr(settings, "retry_max_delay_seconds", 0.01)


@pytest.fixture
async def client():
    c = InternalAPIClient(base_url="http://test")
    await c.start()
    yield c
    await c.aclose()


@pytest.mark.asyncio
@respx.mock
async def test_retries_on_connect_error_then_succeeds(client):
    route = respx.get("http://test/v1/health")
    route.side_effect = [
        httpx.ConnectError("boom"),
        httpx.ConnectError("boom"),
        httpx.Response(200, json={"status": "ok"}),
    ]

    result = await client.health()

    assert result == {"status": "ok"}
    assert route.call_count == 3


@pytest.mark.asyncio
@respx.mock
async def test_retries_on_503_then_succeeds(client):
    route = respx.get("http://test/v1/cities")
    route.side_effect = [
        httpx.Response(503),
        httpx.Response(503),
        httpx.Response(200, json=["Accra", "Kumasi"]),
    ]

    result = await client.list_cities()

    assert result == ["Accra", "Kumasi"]
    assert route.call_count == 3


@pytest.mark.asyncio
@respx.mock
async def test_exhausts_retries_and_raises_unavailable(client):
    route = respx.get("http://test/v1/health")
    route.side_effect = httpx.ConnectError("boom")

    with pytest.raises(UpstreamUnavailableError):
        await client.health()

    assert route.call_count == settings.retry_max_attempts


@pytest.mark.asyncio
@respx.mock
async def test_422_raises_upstream_validation_error_without_retry(client):
    route = respx.get("http://test/v1/forecast/day-ahead")
    route.side_effect = [httpx.Response(422, json={"detail": [{"loc": ["query", "city"], "msg": "required", "type": "missing"}]})]

    with pytest.raises(UpstreamValidationError):
        await client.forecast_dayahead("Accra", None)

    assert route.call_count == 1


@pytest.mark.asyncio
@respx.mock
async def test_timeout_raises_upstream_timeout_error(client):
    route = respx.get("http://test/v1/health")
    route.side_effect = httpx.ReadTimeout("timed out")

    with pytest.raises(UpstreamTimeoutError):
        await client.health()

    assert route.call_count == settings.retry_max_attempts
