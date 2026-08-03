from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from exceptions import (
    UpstreamHTTPError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
    UpstreamValidationError,
    handle_http_error,
    handle_timeout,
    handle_unavailable,
    handle_upstream_validation,
)
from external_api import internal_api_client
from routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await internal_api_client.start()
    yield
    await internal_api_client.aclose()


app = FastAPI(
    title="Frontend-Facing Backend",
    description="Proxy/gateway in front of the internal Ghana Solar Forecast Inference API "
    "at 127.0.0.1:8000. Adds caching, retries, and request validation.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

app.add_exception_handler(UpstreamTimeoutError, handle_timeout)
app.add_exception_handler(UpstreamUnavailableError, handle_unavailable)
app.add_exception_handler(UpstreamHTTPError, handle_http_error)
app.add_exception_handler(UpstreamValidationError, handle_upstream_validation)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
