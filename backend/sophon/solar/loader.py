"""Load precomputed Surya artifacts into Stage 1 output and evidence records.

The request path never runs Surya. ``PrecomputedSolarProvider`` reads the compact
bundle for an event, validates it against the shared artifact contract, and emits
``SolarStageOutput`` plus auditable ``EvidenceRecord`` entries. Future live
inference can implement the same ``SolarProvider`` protocol without changing the
orchestrator.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import ValidationError

from sophon.schemas import (
    ActiveRegion,
    EvidenceRecord,
    SeriesBand,
    SolarFlareForecast,
    SolarStageOutput,
)
from sophon.solar.precompute import (
    BUNDLE_FILES,
    BundleArtifacts,
    BundleValidationError,
    FlareForecastArtifact,
    SolarWindL1Artifact,
    default_bundle_dir,
    load_bundle,
)

DEFAULT_RUN_ID = "solar-stage"


class SolarLoaderError(RuntimeError):
    """Raised when Stage 1 solar artifacts cannot be loaded."""


class SolarBundleNotFoundError(SolarLoaderError):
    """Raised when the event bundle directory or a required artifact is missing."""


class SolarBundleValidationError(SolarLoaderError):
    """Raised when the event bundle is malformed or fails validation."""


@runtime_checkable
class SolarProvider(Protocol):
    """Interface every Stage 1 solar provider implements."""

    def run(
        self,
        event_id: str,
        scenario_time: datetime,
        *,
        run_id: str = DEFAULT_RUN_ID,
    ) -> tuple[SolarStageOutput, list[EvidenceRecord]]: ...


def _utc_scenario_time(scenario_time: datetime) -> datetime:
    if scenario_time.tzinfo is None or scenario_time.utcoffset() is None:
        raise SolarLoaderError(
            f"scenario_time must be timezone-aware UTC; got {scenario_time.isoformat()!r}"
        )
    return scenario_time.astimezone(UTC)


def _format_time(epoch_seconds: int) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).isoformat().replace("+00:00", "Z")


def _evidence_records(
    *,
    artifacts: BundleArtifacts,
    scenario_time: datetime,
    run_id: str,
) -> list[EvidenceRecord]:
    manifest = artifacts.manifest
    flare: FlareForecastArtifact = artifacts.flare_forecast
    regions: list[ActiveRegion] = list(artifacts.active_regions)
    wind: SolarWindL1Artifact = artifacts.solar_wind_l1
    source = manifest.source_urls[0]

    m_index = max(range(len(flare.m_class_prob)), key=flare.m_class_prob.__getitem__)
    x_index = max(range(len(flare.x_class_prob)), key=flare.x_class_prob.__getitem__)
    wind_index = max(range(len(wind.median)), key=wind.median.__getitem__)
    m_peak = flare.m_class_prob[m_index]
    x_peak = flare.x_class_prob[x_index]
    wind_peak = wind.median[wind_index]
    m_time = _format_time(flare.times[m_index])
    x_time = _format_time(flare.times[x_index])
    wind_time = _format_time(wind.times[wind_index])
    largest = max(regions, key=lambda region: region.size_uhem)

    common = {
        "run_id": run_id,
        "stage": "solar",
        "source": source,
        "model": manifest.model,
        "model_version": manifest.model_version,
        "timestamp": scenario_time,
    }
    return [
        EvidenceRecord(
            id="EV-SOL-01",
            claim=(
                f"Surya forecasts a peak M-class flare probability of {m_peak:.3f} at {m_time}."
            ),
            metric="solar_flare_m_class_peak_probability",
            value=float(m_peak),
            unit="probability",
            output=f"mClassProb peak={m_peak:.3f} valid={m_time}",
            uncertainty=flare.uncertainty,
            **common,
        ),
        EvidenceRecord(
            id="EV-SOL-02",
            claim=(
                f"Surya forecasts a peak X-class flare probability of {x_peak:.3f} at {x_time}."
            ),
            metric="solar_flare_x_class_peak_probability",
            value=float(x_peak),
            unit="probability",
            output=f"xClassProb peak={x_peak:.3f} valid={x_time}",
            uncertainty=flare.uncertainty,
            **common,
        ),
        EvidenceRecord(
            id="EV-SOL-03",
            claim=(
                f"Surya segmentation identifies {len(regions)} active region(s); "
                f"largest is {largest.id} ({largest.size_uhem:.1f} uHem)."
            ),
            metric="solar_active_region_count",
            value=len(regions),
            unit="count",
            output=(
                f"activeRegions={len(regions)} largest={largest.id} "
                f"sizeUhem={largest.size_uhem:.1f}"
            ),
            uncertainty=(
                "Active regions derive from the Surya AR segmentation head; mask size and "
                "per-region probabilities are proxy attributes (see bundle caveats)."
            ),
            **common,
        ),
        EvidenceRecord(
            id="EV-SOL-04",
            claim=(
                f"Surya forecasts peak L1 solar wind speed {wind_peak:.1f} km/s "
                f"(p10 {wind.p10[wind_index]:.1f}, p90 {wind.p90[wind_index]:.1f} km/s) "
                f"at {wind_time}."
            ),
            metric="solar_wind_v_l1_peak_kms",
            value=float(wind_peak),
            unit="km/s",
            output=(
                f"v_L1 peak median={wind_peak:.1f} km/s "
                f"p10={wind.p10[wind_index]:.1f} km/s "
                f"p90={wind.p90[wind_index]:.1f} km/s valid={wind_time}"
            ),
            uncertainty=wind.uncertainty,
            **common,
        ),
    ]


def _build_stage(
    *,
    artifacts: BundleArtifacts,
    event_id: str,
    scenario_time: datetime,
    run_id: str,
) -> tuple[SolarStageOutput, list[EvidenceRecord]]:
    manifest = artifacts.manifest
    flare: FlareForecastArtifact = artifacts.flare_forecast
    wind: SolarWindL1Artifact = artifacts.solar_wind_l1
    regions = list(artifacts.active_regions)
    if not flare.times or not wind.times or not regions:
        raise SolarBundleValidationError(
            f"Surya bundle for event {event_id!r} contains empty forecast series"
        )

    caveats = list(manifest.caveats)
    for head in manifest.head_status:
        if head.status != "official_head":
            caveats.append(f"Head '{head.name}' status={head.status}: {head.detail}")

    output = SolarStageOutput(
        event_id=event_id,
        generated_at=scenario_time,
        model=manifest.model,
        model_version=manifest.model_version,
        generation_mode=manifest.generation_mode,
        out_of_sample=manifest.out_of_sample,
        flare_forecast=SolarFlareForecast(
            times=flare.times,
            m_class_prob=flare.m_class_prob,
            x_class_prob=flare.x_class_prob,
        ),
        active_regions=regions,
        solar_wind_l1=SeriesBand(
            times=wind.times,
            median=wind.median,
            p10=wind.p10,
            p90=wind.p90,
        ),
        caveats=caveats,
    )
    evidence = _evidence_records(
        artifacts=artifacts,
        scenario_time=scenario_time,
        run_id=run_id,
    )
    return output, evidence


class PrecomputedSolarProvider:
    """Load the committed compact Surya bundle for an event."""

    def __init__(self, bundle_root: Path | None = None) -> None:
        self.bundle_root = Path(bundle_root) if bundle_root is not None else None

    def bundle_dir(self, event_id: str) -> Path:
        if self.bundle_root is not None:
            return self.bundle_root / event_id
        return default_bundle_dir(event_id)

    def _read_bundle(self, event_id: str) -> BundleArtifacts:
        bundle_dir = self.bundle_dir(event_id)
        if not bundle_dir.is_dir():
            raise SolarBundleNotFoundError(
                f"No Surya precomputed bundle for event {event_id!r}: expected "
                f"directory {bundle_dir}. Run scripts/surya_precompute_gpu.py or "
                "check event_id."
            )

        missing = [name for name in BUNDLE_FILES if not (bundle_dir / name).is_file()]
        if missing:
            missing_paths = ", ".join(str(bundle_dir / name) for name in missing)
            raise SolarBundleNotFoundError(
                f"Surya precomputed bundle for event {event_id!r} is incomplete at "
                f"{bundle_dir}; missing: {missing_paths}"
            )

        try:
            artifacts = load_bundle(bundle_dir)
        except BundleValidationError as exc:
            raise SolarBundleValidationError(
                f"Invalid Surya bundle file {bundle_dir / exc.filename}: {exc.cause}"
            ) from exc
        except (ValidationError, ValueError, OSError) as exc:
            raise SolarBundleValidationError(
                f"Invalid Surya bundle at {bundle_dir}: {exc}"
            ) from exc

        if artifacts.manifest.event_id != event_id:
            raise SolarBundleValidationError(
                f"Surya bundle at {bundle_dir} declares event_id "
                f"{artifacts.manifest.event_id!r}, expected {event_id!r}"
            )
        return artifacts

    def run(
        self,
        event_id: str,
        scenario_time: datetime,
        *,
        run_id: str = DEFAULT_RUN_ID,
    ) -> tuple[SolarStageOutput, list[EvidenceRecord]]:
        normalized_time = _utc_scenario_time(scenario_time)
        artifacts = self._read_bundle(event_id)
        return _build_stage(
            artifacts=artifacts,
            event_id=event_id,
            scenario_time=normalized_time,
            run_id=run_id,
        )


def run_solar_stage(
    event_id: str,
    scenario_time: datetime,
    *,
    run_id: str = DEFAULT_RUN_ID,
    provider: SolarProvider | None = None,
) -> tuple[SolarStageOutput, list[EvidenceRecord]]:
    """Run Stage 1 through the injected provider or the precomputed default."""

    active_provider: SolarProvider = (
        provider if provider is not None else PrecomputedSolarProvider()
    )
    return active_provider.run(event_id, scenario_time, run_id=run_id)
