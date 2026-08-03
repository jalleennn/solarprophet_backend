from fastapi.responses import JSONResponse


class ProxyError(Exception):
    """Base for all proxy-raised errors."""


class UpstreamTimeoutError(ProxyError):
    """Internal API did not respond within the configured timeout after retries."""


class UpstreamUnavailableError(ProxyError):
    """Internal API connection failed, or exhausted retries on a 5xx response."""


class UpstreamHTTPError(ProxyError):
    def __init__(self, status_code: int, body: str):
        self.status_code = status_code
        self.body = body
        super().__init__(f"upstream returned {status_code}")


class UpstreamValidationError(ProxyError):
    """Upstream returned 422 - only expected if our local model drifted from upstream's actual validation."""

    def __init__(self, detail):
        self.detail = detail
        super().__init__("upstream validation error")


async def handle_timeout(request, exc: UpstreamTimeoutError):
    return JSONResponse(status_code=504, content={"error": "upstream_timeout", "message": str(exc)})


async def handle_unavailable(request, exc: UpstreamUnavailableError):
    return JSONResponse(status_code=503, content={"error": "upstream_unavailable", "message": str(exc)})


async def handle_http_error(request, exc: UpstreamHTTPError):
    status = exc.status_code if exc.status_code < 500 else 502
    return JSONResponse(
        status_code=status,
        content={"error": "upstream_error", "status": exc.status_code, "body": exc.body},
    )


async def handle_upstream_validation(request, exc: UpstreamValidationError):
    return JSONResponse(
        status_code=502,
        content={"error": "upstream_validation_error", "detail": exc.detail},
    )
