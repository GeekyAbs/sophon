"""Canonical Pydantic v2 contracts shared by every Sophon track.

Models serialize to camelCase JSON by alias so the FastAPI response matches the
dashboard contract in ``dashboard/src/data/mock/types.ts``. Python code can
construct and access models with snake_case field names.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

RiskState = Literal["nominal", "watch", "warning", "critical"]
AssetType = Literal["satellite", "grid", "aviation"]
DataMode = Literal["replay", "live_cached"]
StageName = Literal["data", "solar", "propagation", "risk"]
OrbitClass = Literal["LEO", "MEO", "GEO"]
GenerationMode = Literal["live_inference", "precomputed", "fallback", "mock"]
Agreement = Literal["agree", "disagree", "unavailable"]
UncertaintyDirection = Literal["reduces", "increases", "neutral"]
ReportMode = Literal["llm", "template"]


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware UTC")
    return value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_to_utc)]
Probability = Annotated[float, Field(ge=0.0, le=1.0)]
Percent = Annotated[float, Field(ge=0.0, le=100.0)]
Score = Annotated[float, Field(ge=0.0, le=100.0)]
KpValue = Annotated[float, Field(ge=0.0, le=9.0)]
EvidenceValue = float | int | str | dict[str, Any] | list[Any]


class SophonModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


def _validate_equal_lengths(model: BaseModel, fields: tuple[str, ...]) -> None:
    lengths = {name: len(getattr(model, name)) for name in fields}
    if len(set(lengths.values())) > 1:
        details = ", ".join(f"{name}={length}" for name, length in lengths.items())
        raise ValueError(f"series lengths must match ({details})")


class EvidenceRecord(SophonModel):
    """One auditable claim/value emitted by a stage.

    The report agent reads these records and may only cite what is here.
    """

    id: str
    run_id: str
    stage: StageName
    claim: str
    metric: str
    value: EvidenceValue
    unit: str
    source: str
    model: str
    model_version: str
    output: str
    timestamp: UtcDatetime
    uncertainty: str


class SeriesBand(SophonModel):
    """Unix-second time series with a p10/median/p90 uncertainty band."""

    times: list[int]
    median: list[float]
    p10: list[float]
    p90: list[float]

    @model_validator(mode="after")
    def _check_lengths(self) -> SeriesBand:
        _validate_equal_lengths(self, ("times", "median", "p10", "p90"))
        return self


class FlareProbability(SophonModel):
    """Hourly flare probability percentages (0-100) for the dashboard."""

    times: list[int]
    m_class: list[Percent]
    x_class: list[Percent]

    @model_validator(mode="after")
    def _check_lengths(self) -> FlareProbability:
        _validate_equal_lengths(self, ("times", "m_class", "x_class"))
        return self


class KpForecast(SophonModel):
    times: list[int]
    kp: list[KpValue]

    @model_validator(mode="after")
    def _check_lengths(self) -> KpForecast:
        _validate_equal_lengths(self, ("times", "kp"))
        return self


class CmeEvent(SophonModel):
    id: str
    launched_at: int
    speed_kms: float = Field(ge=0.0)
    arrival_start: int
    arrival_end: int
    confidence: Probability

    @model_validator(mode="after")
    def _check_window(self) -> CmeEvent:
        if self.arrival_end < self.arrival_start:
            raise ValueError("arrival_end must be on or after arrival_start")
        return self


class PredictedSpaceWeather(SophonModel):
    flare_probability: FlareProbability
    solar_wind: SeriesBand
    kp_forecast: KpForecast
    cme: CmeEvent


class EnvironmentalConditions(SophonModel):
    as_of: UtcDatetime
    solar_wind_speed_kms: float = Field(ge=0.0)
    proton_density_cm3: float = Field(ge=0.0)
    imf_bz_nt: float
    kp: KpValue
    f107: float = Field(ge=0.0)
    euv_index: float = Field(ge=0.0)


class RiskBreakdown(SophonModel):
    drag: Score
    radiation: Score
    charging: Score


class AssetFan(SeriesBand):
    past_times: list[int]
    past_median: list[float]

    @model_validator(mode="after")
    def _check_past_lengths(self) -> AssetFan:
        _validate_equal_lengths(self, ("past_times", "past_median"))
        return self


class AssetRisk(SophonModel):
    asset_id: str
    score: Score
    state: RiskState
    time_to_onset_h: float = Field(ge=0.0)
    breakdown: RiskBreakdown
    fan: AssetFan
    summary: str


class RecommendedAction(SophonModel):
    id: str
    title: str
    detail: str
    eta: str
    severity: RiskState
    evidence_ids: list[str]


class AlertItem(SophonModel):
    id: str
    at_h: float
    state: RiskState
    text: str


class DensityProfilePoint(SophonModel):
    altitude_km: float = Field(ge=0.0)
    quiet_kg_m3: float = Field(ge=0.0)
    storm_kg_m3: float = Field(ge=0.0)


class DecaySeries(SophonModel):
    times: list[int]
    quiet_altitude_km: list[float]
    storm_altitude_km: list[float]

    @model_validator(mode="after")
    def _check_lengths(self) -> DecaySeries:
        _validate_equal_lengths(
            self, ("times", "quiet_altitude_km", "storm_altitude_km")
        )
        return self


class AssetExposureDetail(SophonModel):
    """Physical exposure numbers for the Atmosphere screen and audit trail."""

    asset_id: str
    altitude_km: float = Field(ge=0.0)
    density_quiet_kg_m3: float = Field(ge=0.0)
    density_storm_kg_m3: float = Field(ge=0.0)
    density_ratio: float = Field(ge=0.0)
    drag_acceleration_m_s2: float
    semi_major_axis_decay_m_per_day: float
    altitude_loss_km: float
    remaining_lifetime_years: float | None = None
    uncertainty: str = "factor 2"
    density_profile: list[DensityProfilePoint] = Field(default_factory=list)
    decay_series: DecaySeries | None = None


class UncertaintyFactor(SophonModel):
    name: str
    direction: UncertaintyDirection
    detail: str


class UncertaintySummary(SophonModel):
    arrival_spread_hours: float = Field(ge=0.0)
    confidence: Probability
    confidence_factors: list[UncertaintyFactor] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


class ReportPayload(SophonModel):
    markdown: str
    cited_evidence_ids: list[str] = Field(default_factory=list)
    mode: ReportMode = "template"
    model: str | None = None
    generated_at: UtcDatetime | None = None


class AssetSpec(SophonModel):
    id: str
    name: str
    operator: str = ""
    orbit_class: OrbitClass
    altitude_km: float = Field(gt=0.0)
    inclination_deg: float = Field(ge=0.0, le=180.0)
    mass_kg: float = Field(gt=0.0)
    cross_section_m2: float = Field(gt=0.0)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    drag_coefficient: float = Field(default=2.2, gt=0.0)
    tle_line1: str | None = None
    tle_line2: str | None = None


class OrbitSpec(SophonModel):
    altitude_km: float = Field(gt=0.0)
    inclination_deg: float = Field(ge=0.0, le=180.0)
    mass_kg: float | None = Field(default=None, gt=0.0)
    cross_section_m2: float | None = Field(default=None, gt=0.0)
    drag_coefficient: float = Field(default=2.2, gt=0.0)


class RiskAssessRequest(SophonModel):
    asset_type: AssetType = "satellite"
    event_id: str | None = None
    scenario_time: UtcDatetime | None = None
    assets: list[AssetSpec] | None = None
    orbit: OrbitSpec | None = None
    forecast_horizon_hours: int = Field(default=72, gt=0, le=24 * 30)


class RiskAssessmentResponse(SophonModel):
    run_id: str
    generated_at: UtcDatetime
    scenario_time: int
    event_id: str
    data_mode: DataMode
    environmental: EnvironmentalConditions
    weather: PredictedSpaceWeather
    assets: list[AssetRisk]
    asset_exposure: list[AssetExposureDetail] = Field(default_factory=list)
    actions: list[RecommendedAction]
    evidence: list[EvidenceRecord]
    alerts: list[AlertItem]
    uncertainty: UncertaintySummary
    report: ReportPayload | None = None


class SolarFlareForecast(SophonModel):
    """Stage 1 flare forecast in probability space (0-1)."""

    times: list[int]
    m_class_prob: list[Probability]
    x_class_prob: list[Probability]

    @model_validator(mode="after")
    def _check_lengths(self) -> SolarFlareForecast:
        _validate_equal_lengths(self, ("times", "m_class_prob", "x_class_prob"))
        return self


class ActiveRegion(SophonModel):
    id: str
    size_uhem: float = Field(ge=0.0)
    mag_class: str
    m_prob: Probability
    x_prob: Probability
    disk_x_pct: Percent
    disk_y_pct: Percent
    mask_path: str | None = None


class SolarStageOutput(SophonModel):
    event_id: str
    generated_at: UtcDatetime
    model: str = "Surya 1.0"
    model_version: str
    generation_mode: GenerationMode = "precomputed"
    out_of_sample: bool | None = None
    flare_forecast: SolarFlareForecast
    active_regions: list[ActiveRegion] = Field(default_factory=list)
    solar_wind_l1: SeriesBand
    caveats: list[str] = Field(default_factory=list)


class VLL1CrossCheck(SophonModel):
    propagation_speed_kms: float | None = None
    surya_speed_kms: float | None = None
    delta_kms: float | None = None
    agreement: Agreement = "unavailable"


class PropagationStageOutput(SophonModel):
    event_id: str
    generated_at: UtcDatetime
    weather: PredictedSpaceWeather
    v_l1_cross_check: VLL1CrossCheck | None = None
    caveats: list[str] = Field(default_factory=list)


class RiskStageOutput(SophonModel):
    event_id: str
    generated_at: UtcDatetime
    assets: list[AssetRisk]
    asset_exposure: list[AssetExposureDetail] = Field(default_factory=list)
    actions: list[RecommendedAction] = Field(default_factory=list)
    alerts: list[AlertItem] = Field(default_factory=list)
    uncertainty: UncertaintySummary


__all__ = [
    "ActiveRegion",
    "Agreement",
    "AlertItem",
    "AssetExposureDetail",
    "AssetFan",
    "AssetRisk",
    "AssetSpec",
    "AssetType",
    "CmeEvent",
    "DataMode",
    "DecaySeries",
    "DensityProfilePoint",
    "EnvironmentalConditions",
    "EvidenceRecord",
    "EvidenceValue",
    "FlareProbability",
    "GenerationMode",
    "KpForecast",
    "KpValue",
    "OrbitClass",
    "OrbitSpec",
    "Percent",
    "PredictedSpaceWeather",
    "Probability",
    "PropagationStageOutput",
    "RecommendedAction",
    "ReportMode",
    "ReportPayload",
    "RiskAssessmentResponse",
    "RiskAssessRequest",
    "RiskBreakdown",
    "RiskStageOutput",
    "RiskState",
    "Score",
    "SeriesBand",
    "SolarFlareForecast",
    "SolarStageOutput",
    "SophonModel",
    "StageName",
    "UncertaintyDirection",
    "UncertaintyFactor",
    "UncertaintySummary",
    "UtcDatetime",
    "VLL1CrossCheck",
]
