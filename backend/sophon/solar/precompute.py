"""Precompute the compact Surya solar artifact bundle.

Real Surya inference runs once on a GPU/Colab and writes a small JSON bundle under
``backend/data/surya_precomputed/<event_id>/``. This module defines the bundle
contract, a deterministic CPU ``--dry-run``/mock generator for CI, and the CLI
used by the runbook. The request path never runs Surya: ``sophon.solar.loader``
reads the committed bundle instead.

Usage::

    python -m sophon.solar.precompute --dry-run --event-id 2024-05-10
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError, model_validator

from sophon.schemas import (
    ActiveRegion,
    GenerationMode,
    SeriesBand,
    SolarFlareForecast,
    SophonModel,
    UtcDatetime,
)

DEFAULT_EVENT_ID = "2024-05-10"
MODEL = "Surya 1.0"
MODEL_VERSION = "surya.366m.v1.0"
HF_REPO_ID = "nasa-ibm-ai4science/Surya-1.0"
SOURCE_URLS = [
    "https://huggingface.co/nasa-ibm-ai4science/Surya-1.0",
    "https://github.com/NASA-IMPACT/Surya",
    "https://huggingface.co/datasets/nasa-ibm-ai4science/core-sdo",
]
TRAINING_ERA = (2011, 2019)

MANIFEST_FILE = "manifest.json"
FLARE_FILE = "flare_forecast.json"
REGIONS_FILE = "active_regions.json"
SOLAR_WIND_FILE = "solar_wind_l1.json"
PREVIEW_FILE = "preview_aia171.png"
BUNDLE_FILES = (MANIFEST_FILE, FLARE_FILE, REGIONS_FILE, SOLAR_WIND_FILE)
ARTIFACT_FILES = (FLARE_FILE, REGIONS_FILE, SOLAR_WIND_FILE)

FLARE_HOURS = 24
SOLAR_WIND_HOURS = 4 * 24


class PrecomputeError(RuntimeError):
    """Raised when the precompute pipeline cannot run as requested."""


class BundleOverwriteError(PrecomputeError):
    """Raised when a bundle would overwrite an existing real artifact set."""


class HeadStatus(SophonModel):
    """Honest provenance for each Surya task head in a bundle."""

    name: str
    status: Literal["official_head", "fallback_proxy", "mock"]
    detail: str


class BundleManifest(SophonModel):
    event_id: str
    model: str = MODEL
    model_version: str = MODEL_VERSION
    generation_mode: GenerationMode
    out_of_sample: bool
    generated_at: UtcDatetime
    input_timestamps: list[UtcDatetime]
    source_urls: list[str] = Field(min_length=1)
    hf_repo_id: str | None = None
    hf_revision: str | None = None
    head_status: list[HeadStatus] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    preview_file: str | None = None


class FlareForecastArtifact(SolarFlareForecast):
    uncertainty: str

    @model_validator(mode="after")
    def _check_monotonic_times(self) -> FlareForecastArtifact:
        if any(a >= b for a, b in zip(self.times, self.times[1:], strict=False)):
            raise ValueError("flare forecast times must be strictly increasing")
        return self


class SolarWindL1Artifact(SeriesBand):
    unit: Literal["km/s"] = "km/s"
    uncertainty: str

    @model_validator(mode="after")
    def _check_band(self) -> SolarWindL1Artifact:
        if any(a >= b for a, b in zip(self.times, self.times[1:], strict=False)):
            raise ValueError("solar wind times must be strictly increasing")
        for p10, median, p90 in zip(self.p10, self.median, self.p90, strict=True):
            if not (p10 <= median <= p90):
                raise ValueError("solar wind band must satisfy p10 <= median <= p90")
        return self


RegionsArtifact = Annotated[list[ActiveRegion], Field(min_length=1)]
_REGIONS_ADAPTER = TypeAdapter(RegionsArtifact)


class _RequiredBundleFiles(SophonModel):
    manifest: dict[str, Any]
    flare_forecast: dict[str, Any]
    active_regions: list[Any]
    solar_wind_l1: dict[str, Any]


class BundleArtifacts(SophonModel):
    manifest: BundleManifest
    flare_forecast: FlareForecastArtifact
    active_regions: RegionsArtifact
    solar_wind_l1: SolarWindL1Artifact


class BundleValidationError(ValueError):
    """Raised when one bundle artifact file fails validation."""

    def __init__(self, filename: str, cause: Exception) -> None:
        super().__init__(f"{filename}: {cause}")
        self.filename = filename
        self.cause = cause


def default_bundle_dir(event_id: str) -> Path:
    """Return the committed-bundle directory for an event."""

    return Path(__file__).resolve().parents[2] / "data" / "surya_precomputed" / event_id


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise PrecomputeError("timestamps must be timezone-aware (UTC)")
    return value.astimezone(UTC)


def _default_start_time(event_id: str) -> datetime:
    try:
        day = date.fromisoformat(event_id)
    except ValueError as exc:
        raise PrecomputeError(
            f"event_id {event_id!r} is not an ISO date (YYYY-MM-DD)"
        ) from exc
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


def _is_out_of_sample(start: datetime) -> bool:
    first, last = TRAINING_ERA
    return not (first <= start.year <= last)


def _hourly_times(start: datetime, hours: int) -> list[int]:
    return [int((start + timedelta(hours=offset)).timestamp()) for offset in range(hours)]


def _mock_flare_forecast(start: datetime) -> FlareForecastArtifact:
    times = _hourly_times(start, FLARE_HOURS)
    m_probs: list[float] = []
    x_probs: list[float] = []
    for hour in range(FLARE_HOURS):
        bump = math.exp(-((hour - 11) ** 2) / 50.0)
        m_prob = 0.12 + 0.34 * bump + 0.015 * math.sin(hour / 2.0)
        x_prob = 0.02 + 0.14 * bump + 0.006 * math.cos(hour / 3.0)
        m_probs.append(round(min(0.95, max(0.0, m_prob)), 3))
        x_probs.append(round(min(0.60, max(0.0, x_prob)), 3))
    return FlareForecastArtifact(
        times=times,
        m_class_prob=m_probs,
        x_class_prob=x_probs,
        uncertainty=(
            "Mock/dry-run placeholder: synthetic hourly probabilities for CPU validation only; "
            "not Surya head inference."
        ),
    )


def _mock_active_regions() -> list[ActiveRegion]:
    return [
        ActiveRegion(
            id="MOCK-AR-01",
            size_uhem=1180.0,
            mag_class="beta-gamma-delta",
            m_prob=0.42,
            x_prob=0.11,
            disk_x_pct=57.0,
            disk_y_pct=41.0,
        ),
        ActiveRegion(
            id="MOCK-AR-02",
            size_uhem=420.0,
            mag_class="beta-gamma",
            m_prob=0.18,
            x_prob=0.03,
            disk_x_pct=22.0,
            disk_y_pct=63.0,
        ),
        ActiveRegion(
            id="MOCK-AR-03",
            size_uhem=240.0,
            mag_class="beta",
            m_prob=0.09,
            x_prob=0.01,
            disk_x_pct=77.0,
            disk_y_pct=28.0,
        ),
    ]


def _mock_solar_wind(start: datetime) -> SolarWindL1Artifact:
    times = _hourly_times(start, SOLAR_WIND_HOURS)
    median: list[float] = []
    p10: list[float] = []
    p90: list[float] = []
    for hour in range(SOLAR_WIND_HOURS):
        bump = math.exp(-((hour - 12) ** 2) / 128.0)
        mid = 420.0 + 360.0 * bump + 8.0 * math.sin(hour / 6.0)
        spread = 0.05 + 0.08 * bump
        mid = round(mid, 2)
        median.append(mid)
        p10.append(round(mid * (1.0 - spread), 2))
        p90.append(round(mid * (1.0 + spread), 2))
    return SolarWindL1Artifact(
        times=times,
        median=median,
        p10=p10,
        p90=p90,
        unit="km/s",
        uncertainty=(
            "Mock/dry-run placeholder: synthetic p10/median/p90 band for CPU validation only; "
            "not Surya v_L1 head inference."
        ),
    )


def _mock_manifest(
    event_id: str,
    start: datetime,
    generated_at: datetime,
) -> BundleManifest:
    out_of_sample = _is_out_of_sample(start)
    caveats = [
        "Mock/dry-run placeholder generated on CPU: all values are synthetic and must not be "
        "presented as Surya inference or an operational forecast.",
        "Surya task heads (solar_flares_surya, ar_segmentation_surya, solar_wind_surya) are "
        "not wired in dry-run mode.",
    ]
    if out_of_sample:
        caveats.append(
            f"{event_id} lies outside Surya's {TRAINING_ERA[0]}-{TRAINING_ERA[1]} training era; "
            "flagged out-of-sample (out_of_sample=true)."
        )
    return BundleManifest(
        event_id=event_id,
        model=MODEL,
        model_version=MODEL_VERSION,
        generation_mode="mock",
        out_of_sample=out_of_sample,
        generated_at=generated_at,
        input_timestamps=[start - timedelta(hours=1), start],
        source_urls=SOURCE_URLS,
        hf_repo_id=HF_REPO_ID,
        hf_revision=None,
        head_status=[
            HeadStatus(
                name="base_forecast",
                status="mock",
                detail="Dry-run placeholder; no Surya checkpoint loaded or executed.",
            ),
            HeadStatus(
                name="solar_flares_surya",
                status="mock",
                detail="Synthetic M/X probability series; official head unavailable in dry-run.",
            ),
            HeadStatus(
                name="ar_segmentation_surya",
                status="mock",
                detail="Synthetic active-region table; official head unavailable in dry-run.",
            ),
            HeadStatus(
                name="solar_wind_surya",
                status="mock",
                detail="Synthetic v_L1 band; official head unavailable in dry-run.",
            ),
        ],
        caveats=caveats,
        preview_file=None,
    )


def _ensure_writable(output_dir: Path, *, force: bool) -> None:
    if not output_dir.exists() or not any(output_dir.iterdir()):
        return

    manifest_path = output_dir / MANIFEST_FILE
    if manifest_path.is_file():
        try:
            existing = BundleManifest.model_validate_json(manifest_path.read_text())
        except (ValidationError, ValueError) as exc:
            raise BundleOverwriteError(
                f"Refusing to overwrite unreadable bundle manifest at {manifest_path}; "
                "overwriting must be forced with --force."
            ) from exc
        if existing.generation_mode != "mock":
            if force:
                return
            raise BundleOverwriteError(
                f"Refusing to overwrite existing {existing.generation_mode} bundle at "
                f"{output_dir}; overwriting must be forced with --force."
            )
        return

    if any((output_dir / name).exists() for name in BUNDLE_FILES):
        raise BundleOverwriteError(
            f"Refusing to overwrite partial/unknown bundle files at {output_dir}; "
            "overwriting must be forced with --force."
        )


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _dump_model(model: BaseModel) -> Any:
    return model.model_dump(mode="json", by_alias=True)


def run_precompute(
    *,
    event_id: str = DEFAULT_EVENT_ID,
    output_dir: Path | None = None,
    dry_run: bool = False,
    force: bool = False,
    start_time: datetime | None = None,
    generated_at: datetime | None = None,
) -> BundleManifest:
    """Generate a Surya artifact bundle.

    ``dry_run=True`` writes a deterministic, clearly-labelled mock bundle on CPU
    with no GPU or network dependencies. Real inference mode is wired separately
    for GPU/Colab execution and is intentionally not faked here.
    """

    if not dry_run:
        raise PrecomputeError(
            "Real Surya inference needs the GPU/Colab path and is not enabled in the CPU CLI "
            "yet. Pass --dry-run for a clearly labelled CPU mock bundle; see the Surya runbook."
        )

    start = _utc(start_time) if start_time is not None else _default_start_time(event_id)
    target = Path(output_dir) if output_dir is not None else default_bundle_dir(event_id)
    _ensure_writable(target, force=force)

    generated = (
        _utc(generated_at) if generated_at is not None else datetime.now(UTC)
    )

    manifest = _mock_manifest(event_id, start, generated)
    flare = _mock_flare_forecast(start)
    regions = _mock_active_regions()
    solar_wind = _mock_solar_wind(start)

    target.mkdir(parents=True, exist_ok=True)
    _write_json(target / FLARE_FILE, _dump_model(flare))
    _write_json(
        target / REGIONS_FILE,
        [_dump_model(region) for region in regions],
    )
    _write_json(target / SOLAR_WIND_FILE, _dump_model(solar_wind))
    _write_json(target / MANIFEST_FILE, _dump_model(manifest))

    return manifest


def load_bundle(bundle_dir: Path) -> BundleArtifacts:
    """Parse and validate all bundle artifacts, preserving the offending filename."""

    root = Path(bundle_dir)
    presence_payload: dict[str, Any] = {}
    if (root / MANIFEST_FILE).is_file():
        presence_payload["manifest"] = {}
    if (root / FLARE_FILE).is_file():
        presence_payload["flare_forecast"] = {}
    if (root / REGIONS_FILE).is_file():
        presence_payload["active_regions"] = []
    if (root / SOLAR_WIND_FILE).is_file():
        presence_payload["solar_wind_l1"] = {}
    _RequiredBundleFiles.model_validate(presence_payload)

    def _parse(filename: str, parser: Any) -> Any:
        try:
            return parser((root / filename).read_text())
        except (ValidationError, ValueError) as exc:
            raise BundleValidationError(filename, exc) from exc

    return BundleArtifacts(
        manifest=_parse(MANIFEST_FILE, BundleManifest.model_validate_json),
        flare_forecast=_parse(FLARE_FILE, FlareForecastArtifact.model_validate_json),
        active_regions=_parse(REGIONS_FILE, _REGIONS_ADAPTER.validate_json),
        solar_wind_l1=_parse(
            SOLAR_WIND_FILE, SolarWindL1Artifact.model_validate_json
        ),
    )


def validate_bundle(bundle_dir: Path) -> BundleManifest:
    """Validate all bundle files against the artifact schemas and invariants."""

    try:
        return load_bundle(bundle_dir).manifest
    except BundleValidationError as exc:
        if isinstance(exc.cause, ValidationError):
            raise exc.cause from exc
        raise ValueError(str(exc)) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m sophon.solar.precompute",
        description="Generate the compact precomputed Surya artifact bundle.",
    )
    parser.add_argument(
        "--event-id",
        default=DEFAULT_EVENT_ID,
        help=f"Event ID / ISO date (default: {DEFAULT_EVENT_ID}).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Bundle output directory (default: backend/data/surya_precomputed/<event_id>/).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run on CPU with clearly labelled mock/placeholder artifacts (no GPU/network).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting an existing non-mock bundle.",
    )
    args = parser.parse_args(argv)

    try:
        manifest = run_precompute(
            event_id=args.event_id,
            output_dir=args.output_dir,
            dry_run=args.dry_run,
            force=args.force,
        )
    except (PrecomputeError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    target = args.output_dir if args.output_dir is not None else default_bundle_dir(args.event_id)
    print(f"Wrote {manifest.generation_mode} Surya bundle for {manifest.event_id} to {target}")
    print(f"model: {manifest.model} ({manifest.model_version})")
    print("artifacts: " + ", ".join(BUNDLE_FILES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
