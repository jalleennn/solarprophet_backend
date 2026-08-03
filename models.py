from pydantic import BaseModel, Field


class System(BaseModel):
    """Inline PV-system spec (the alternative to a preset name). Mirrors the internal API's System schema."""

    model: str = "cec"
    surface_tilt: float = 6.0
    surface_azimuth: float = 180.0
    tracking: bool = False
    module: str | None = None
    inverter: str | None = None
    modules_per_string: int = 1
    strings_per_inverter: int = 1
    dc_capacity_kw: float | None = None
    gamma_pdc: float = -0.004
    inverter_efficiency: float = 0.96
    albedo: float = 0.25
    racking_model: str = "open_rack"
    module_type: str = "glass_polymer"
    losses_pct: float = 14.0

    model_config = {"extra": "forbid"}


class EnergyDayAheadRequest(BaseModel):
    city: str
    date: str | None = None
    system: str | System = "default_5kw"

    model_config = {"extra": "forbid"}


class EnergyWeeklyRequest(BaseModel):
    city: str
    system: str | System = "default_5kw"

    model_config = {"extra": "forbid"}


class EnergyMonthlyRequest(BaseModel):
    city: str
    month: int = Field(ge=1, le=12)
    system: str | System = "default_5kw"

    model_config = {"extra": "forbid"}


class PredictRequest(BaseModel):
    """Low-level: caller supplies feature rows, server skips the live fetch.

    Row shape varies by horizon (day-ahead needs recent_actuals, weekly needs
    encoder + lead) so `rows` stays a loosely-typed list of dicts here.
    """

    city: str
    lead: int | None = Field(default=None, ge=1, le=7)
    rows: list[dict]

    model_config = {"extra": "forbid"}
