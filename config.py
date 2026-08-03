import os


class Settings:
    internal_api_base_url: str = os.getenv("INTERNAL_API_BASE_URL", "http://127.0.0.1:8000")

    request_timeout_seconds: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "10.0"))
    connect_timeout_seconds: float = float(os.getenv("CONNECT_TIMEOUT_SECONDS", "3.0"))

    retry_max_attempts: int = int(os.getenv("RETRY_MAX_ATTEMPTS", "3"))
    retry_base_delay_seconds: float = float(os.getenv("RETRY_BASE_DELAY_SECONDS", "0.25"))
    retry_max_delay_seconds: float = float(os.getenv("RETRY_MAX_DELAY_SECONDS", "2.0"))

    cache_maxsize: int = int(os.getenv("CACHE_MAXSIZE", "512"))

    # Per-endpoint-class TTLs (seconds)
    ttl_static_lookup: int = int(os.getenv("TTL_STATIC_LOOKUP", "3600"))  # cities/modules/inverters/systems
    ttl_forecast: int = int(os.getenv("TTL_FORECAST", "300"))  # forecast dayahead/weekly/monthly
    ttl_energy: int = int(os.getenv("TTL_ENERGY", "300"))  # energy dayahead/weekly/monthly
    ttl_health: int = int(os.getenv("TTL_HEALTH", "5"))

    cors_allow_origins: list[str] = os.getenv("CORS_ALLOW_ORIGINS", "*").split(",")


settings = Settings()
