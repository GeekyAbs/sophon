"""Drag-Based Ensemble Model (DBEM) wrapper and analytic fallback.

DBEM (https://github.com/mdumbovic/DBEM) is an external drag-based CME
propagation model (Vršnak et al. 2013, A&A 558, A49; Dumbović et al. 2018). CI
and offline teammates must not depend on installing that repository, so this
module provides two interchangeable paths:

* ``run_external_dbem`` writes the upstream ``INPUT/CME_input.csv`` and
  ``INPUT/model_input.txt`` files, runs ``dbem.py``, and parses
  ``OUTPUT/results.txt`` plus ``OUTPUT/ensemble_runs.txt``.
* ``run_analytic_dbem`` is a pure NumPy drag-based ensemble fallback. It samples
  CME speed, half-width, background solar wind speed, and drag parameter from
  normal uncertainty distributions with a seedable ``numpy.random.Generator``
  and solves the analytic Vršnak (2013) drag equation for every member.

``run_dbem`` selects the external tool when a DBEM checkout is configured (via
``dbem_root`` or the ``SOPHON_DBEM_ROOT`` / ``DBEM_ROOT`` environment variable),
otherwise it uses the deterministic analytic fallback.

The fallback is an ensemble estimate, not a full MHD simulation. Results carry
``method``, ``model``, and ``model_version`` so evidence/reporting can clearly
distinguish an external DBEM run (``external_dbem``) from the analytic fallback
(``analytic_fallback``).

Units
-----
The Stage 2 contract uses SI-ish units internally: CME speed and arrival speed
are metres per second (``*_m_s`` or documented ``arrival_speed`` in m/s), times
are timezone-aware UTC datetimes, and probabilities are in [0, 1]. The upstream
DBEM text files still use km/s and DBEM's own drag-parameter convention
(``gamma`` input ~0.1, converted to km^-1 by multiplying by 1e-7 inside DBEM);
``write_dbem_inputs`` and the external parser convert at that boundary.
"""

from __future__ import annotations

import csv
import math
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import Field, model_validator

from sophon.schemas import Probability, SophonModel, UtcDatetime

# ---------------------------------------------------------------------------
# Constants and defaults
# ---------------------------------------------------------------------------

# Source for geometry/unit conventions: mdumbovic/DBEM (v0.46b)
# DBM_functions.py DBM_CONSTANTS() uses AU = 214.939 R_sun and R_sun = 6.955e5 km.
AU_IN_SOLAR_RADII = 214.939
SOLAR_RADIUS_KM = 6.955e5
AU_KM = AU_IN_SOLAR_RADII * SOLAR_RADIUS_KM

# Source for drag scaling: DBEM DBM_functions.DBM_Rva multiplies the model-input
# gamma by 1e-7 to obtain gamma in km^-1 (Vrsnak et al. 2013 convention).
DRAG_GAMMA_KM_SCALE = 1e-7

# Source for defaults: mdumbovic/DBEM example INPUT/model_input.txt (v0.46b):
# gamma = 0.1, gamma_err = 0.05, wc = 350 km/s, wc_err = 50 km/s, R0 = 21.5 R_sun.
DEFAULT_GAMMA = 0.1
DEFAULT_GAMMA_SIGMA = 0.05
DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_M_S = 350_000.0
DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_SIGMA_M_S = 50_000.0
DEFAULT_R0_SOLAR_RADII = 21.5

# DBEM expects an ensemble of measured CME speeds/half-widths (see readme); a
# single DONKI analysis has none. These conservative spread defaults are
# fallback-only assumptions, not facts from the upstream tool.
DEFAULT_SPEED_SIGMA_FRACTION = 0.10
DEFAULT_HALF_WIDTH_SIGMA_DEG = 5.0
DEFAULT_ENSEMBLE_MEMBERS = 1000
DEFAULT_RNG_SEED = 42

ANALYTIC_METHOD: Literal["analytic_fallback"] = "analytic_fallback"
EXTERNAL_METHOD: Literal["external_dbem"] = "external_dbem"
ANALYTIC_MODEL = "Sophon analytic drag-based ensemble (Vršnak 2013)"
ANALYTIC_MODEL_VERSION = "dbem-analytic-vrsnak2013-1.0"
EXTERNAL_MODEL = "DBEM (Drag-Based Ensemble Model)"
EXTERNAL_MODEL_VERSION = "DBEM-0.46b"

DBEM_TARGET_CODES: dict[str, int] = {
    "MERCURY": 1,
    "VENUS": 2,
    "EARTH": 3,
    "MARS": 4,
    "STA": 5,
    "STEREOA": 5,
    "STB": 6,
    "STEREOB": 6,
}
DBEM_CODE_TARGETS: dict[int, str] = {
    1: "Mercury",
    2: "Venus",
    3: "Earth",
    4: "Mars",
    5: "STEREO A",
    6: "STEREO B",
}

_DATETIME_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
)
_NUMBER_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


class DbemError(RuntimeError):
    """Base class for DBEM wrapper errors."""


class DbemInputError(DbemError, ValueError):
    """Raised when DBEM inputs are invalid."""


class DbemParseError(DbemError, ValueError):
    """Raised when upstream DBEM output files cannot be parsed."""


class DbemExecutionError(DbemError):
    """Raised when the external DBEM tool fails to run."""


class DbemUnavailableError(DbemExecutionError):
    """Raised when an external DBEM checkout cannot be located."""


class DbemResult(SophonModel):
    """Typed DBEM ensemble result aligned with the Stage 2 contract.

    Arrival times are timezone-aware UTC datetimes. ``arrival_speed`` is the
    ensemble median arrival speed in **m/s** (use ``arrival_speed_kms`` only for
    display). ``arrival_probability`` is a fraction in [0, 1]; upstream DBEM
    prints a percentage, which the wrapper converts.
    """

    arrival_p10: UtcDatetime
    arrival_median: UtcDatetime
    arrival_p90: UtcDatetime
    arrival_speed: float = Field(
        ge=0.0,
        description="Ensemble median arrival speed in m/s (Stage 2 contract unit).",
    )
    arrival_probability: Probability
    ensemble_members: int = Field(ge=1)

    arrival_speed_p10: float | None = Field(
        default=None,
        ge=0.0,
        description="10th percentile arrival speed in m/s, when available.",
    )
    arrival_speed_p90: float | None = Field(
        default=None,
        ge=0.0,
        description="90th percentile arrival speed in m/s, when available.",
    )

    method: Literal["external_dbem", "analytic_fallback"] = ANALYTIC_METHOD
    model: str = ANALYTIC_MODEL
    model_version: str = ANALYTIC_MODEL_VERSION
    target: str = "Earth"
    cme_start_time: UtcDatetime | None = None
    caveats: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_ordering(self) -> DbemResult:
        if not (self.arrival_p10 <= self.arrival_median <= self.arrival_p90):
            raise ValueError(
                "arrival percentiles must satisfy p10 <= median <= p90 "
                f"(got {self.arrival_p10.isoformat()}, "
                f"{self.arrival_median.isoformat()}, {self.arrival_p90.isoformat()})"
            )
        return self

    @property
    def arrival_speed_m_s(self) -> float:
        """Explicit-unit alias for ``arrival_speed``."""

        return self.arrival_speed

    @property
    def arrival_speed_kms(self) -> float:
        """Display/API convenience; canonical result field is m/s."""

        return self.arrival_speed / 1000.0

    @property
    def is_fallback(self) -> bool:
        return self.method == ANALYTIC_METHOD

    @property
    def arrival_start_epoch(self) -> int:
        return int(self.arrival_p10.timestamp())

    @property
    def arrival_end_epoch(self) -> int:
        return int(self.arrival_p90.timestamp())


class DbemEnsembleRun(SophonModel):
    """One parsed row from upstream ``OUTPUT/ensemble_runs.txt``."""

    transit_hours: float
    arrival_time: UtcDatetime
    arrival_speed_kms: float
    hit_target: bool
    cme_start_time: UtcDatetime | None = None
    initial_speed_kms: float | None = None
    gamma: float | None = None
    solar_wind_speed_kms: float | None = None
    half_width_deg: float | None = None
    longitude_deg: float | None = None


class DbemResultsSummary(SophonModel):
    """Parsed rows from upstream ``OUTPUT/results.txt``."""

    ci_down: UtcDatetime
    median: UtcDatetime
    ci_up: UtcDatetime
    transit_hours_ci_down: float
    transit_hours_median: float
    transit_hours_ci_up: float
    arrival_speed_kms_ci_down: float
    arrival_speed_kms_median: float
    arrival_speed_kms_ci_up: float


def _normalize_target(target: str | int) -> tuple[int, str]:
    if isinstance(target, bool):
        raise DbemInputError(f"Invalid DBEM target {target!r}")
    if isinstance(target, int):
        if target not in DBEM_CODE_TARGETS:
            raise DbemInputError(f"Invalid DBEM target code {target!r}; expected 1-6")
        return target, DBEM_CODE_TARGETS[target]
    key = re.sub(r"[\s_-]+", "", str(target).strip().upper())
    code = DBEM_TARGET_CODES.get(key)
    if code is None:
        raise DbemInputError(
            f"Unsupported DBEM target {target!r}; expected one of "
            "Mercury, Venus, Earth, Mars, STEREO-A/STA, STEREO-B/STB"
        )
    return code, DBEM_CODE_TARGETS[code]


def _as_utc(value: datetime, field_name: str = "timestamp") -> datetime:
    if not isinstance(value, datetime):
        raise DbemInputError(f"{field_name} must be a datetime, got {type(value).__name__}")
    if value.tzinfo is None or value.utcoffset() is None:
        raise DbemInputError(f"{field_name} must be timezone-aware UTC")
    return value.astimezone(UTC)


def _finite_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool):
        raise DbemInputError(f"{field_name} must be a number, got bool")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise DbemInputError(f"{field_name} must be a number, got {value!r}") from exc
    if not math.isfinite(number):
        raise DbemInputError(f"{field_name} must be finite, got {value!r}")
    return number


def _validate_common_inputs(
    *,
    cme_start_time: datetime,
    cme_speed_m_s: float,
    half_width_deg: float,
    solar_wind_speed_m_s: float,
    gamma: float,
    r0_solar_radii: float,
    ensemble_members: int | None = None,
    seed: int | None = None,
) -> tuple[datetime, float, float, float, float, float]:
    start = _as_utc(cme_start_time, "cme_start_time")
    speed = _finite_float(cme_speed_m_s, "cme_speed_m_s")
    if speed <= 0:
        raise DbemInputError(f"cme_speed_m_s must be positive, got {speed}")
    half_width = _finite_float(half_width_deg, "half_width_deg")
    if not 0 < half_width < 90:
        raise DbemInputError(f"half_width_deg must lie strictly between 0 and 90, got {half_width}")
    wind = _finite_float(solar_wind_speed_m_s, "solar_wind_speed_m_s")
    if wind < 0:
        raise DbemInputError(f"solar_wind_speed_m_s must be non-negative, got {wind}")
    drag = _finite_float(gamma, "gamma")
    if drag < 0:
        raise DbemInputError(f"gamma must be non-negative, got {drag}")
    r0 = _finite_float(r0_solar_radii, "r0_solar_radii")
    if r0 <= 0:
        raise DbemInputError(f"r0_solar_radii must be positive, got {r0}")
    if ensemble_members is not None:
        if isinstance(ensemble_members, bool) or not isinstance(ensemble_members, int):
            raise DbemInputError(f"ensemble_members must be an integer, got {ensemble_members!r}")
        if ensemble_members < 1:
            raise DbemInputError(f"ensemble_members must be at least 1, got {ensemble_members}")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise DbemInputError(f"seed must be an integer or None, got {seed!r}")
    return start, speed, half_width, wind, drag, r0


def _wrap_angle_deg(angle: np.ndarray | float) -> np.ndarray:
    return (np.asarray(angle, dtype=float) + 180.0) % 360.0 - 180.0


def _cone_factor(phi_deg: np.ndarray, omega_deg: np.ndarray) -> np.ndarray:
    """DBM angular cone factor K from DBEM ``DBM_functions.Cone_fct``."""

    phi = np.deg2rad(phi_deg)
    omega = np.deg2rad(np.clip(omega_deg, 1e-6, 89.0))
    cos_phi = np.cos(phi)
    tan_omega = np.tan(omega)
    radicand = np.clip(cos_phi**2 + tan_omega**2 - 1.0, 0.0, None)
    return (cos_phi + np.sqrt(radicand)) / (1.0 + tan_omega)


def _radial_distance_km(
    t_seconds: np.ndarray,
    *,
    r0_km: np.ndarray,
    v0_kms: np.ndarray,
    wind_kms: np.ndarray,
    gamma_km_inv: np.ndarray,
) -> np.ndarray:
    """Integrated Vršnak (2013) drag solution: radial distance in km at time t.

    ``dv/dt = -gamma * (v - w) * |v - w|`` is integrated analytically. For a
    fast CME (v0 > w) the log term is positive; for a slow CME (v0 < w) drag
    accelerates it toward w and the log term changes sign.
    """

    delta = v0_kms - wind_kms
    lam = gamma_km_inv * np.abs(delta)  # 1/s
    has_drag = gamma_km_inv > 0.0
    safe_gamma = np.where(has_drag, gamma_km_inv, 1.0)
    signed_gamma = np.where(delta >= 0.0, safe_gamma, -safe_gamma)
    drag_displacement = np.where(
        has_drag,
        np.log1p(lam * t_seconds) / signed_gamma,
        delta * t_seconds,
    )
    return r0_km + wind_kms * t_seconds + drag_displacement


def _solve_transit_times_seconds(
    *,
    r0_km: np.ndarray,
    v0_kms: np.ndarray,
    wind_kms: np.ndarray,
    gamma_km_inv: np.ndarray,
    target_radius_km: float,
) -> np.ndarray:
    """Vectorized monotonic bisection for each member's target arrival time."""

    distance_to_target = target_radius_km - r0_km
    needs_travel = distance_to_target > 0.0
    if not np.any(needs_travel):
        return np.zeros_like(r0_km)

    effective_speed = np.maximum(np.maximum(v0_kms, wind_kms), 1e-6)
    hi = np.maximum(distance_to_target / effective_speed, 1.0)
    lo = np.zeros_like(hi)

    def distance_at(t: np.ndarray) -> np.ndarray:
        return _radial_distance_km(
            t,
            r0_km=r0_km,
            v0_kms=v0_kms,
            wind_kms=wind_kms,
            gamma_km_inv=gamma_km_inv,
        )

    # Expand the upper bracket until every travelling member has passed target.
    for _ in range(200):
        still_short = needs_travel & (distance_at(hi) < target_radius_km)
        if not np.any(still_short):
            break
        hi = np.where(still_short, hi * 2.0, hi)
    else:  # pragma: no cover - defensive against pathological zero-speed input
        raise DbemInputError("Could not bracket CME arrival time for DBEM fallback")

    for _ in range(80):
        mid = 0.5 * (lo + hi)
        arrived = distance_at(mid) >= target_radius_km
        hi = np.where(arrived, mid, hi)
        lo = np.where(arrived, lo, mid)

    times = 0.5 * (lo + hi)
    return np.where(needs_travel, times, 0.0)


def _arrival_speed_kms(
    t_seconds: np.ndarray,
    *,
    v0_kms: np.ndarray,
    wind_kms: np.ndarray,
    gamma_km_inv: np.ndarray,
) -> np.ndarray:
    delta = v0_kms - wind_kms
    lam = gamma_km_inv * np.abs(delta)
    return wind_kms + delta / (1.0 + lam * t_seconds)


def _non_negative_sigma(value: Any, field_name: str) -> float:
    number = _finite_float(value, field_name)
    if number < 0:
        raise DbemInputError(f"{field_name} must be non-negative, got {number}")
    return number


def _epoch_to_utc(value: float) -> datetime:
    return datetime.fromtimestamp(float(value), tz=UTC)


def run_analytic_dbem(
    cme_start_time: datetime,
    cme_speed_m_s: float,
    half_width_deg: float,
    solar_wind_speed_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_M_S,
    gamma: float = DEFAULT_GAMMA,
    *,
    cme_longitude_deg: float = 0.0,
    target_longitude_deg: float = 0.0,
    target: str | int = "Earth",
    target_distance_au: float = 1.0,
    r0_solar_radii: float = DEFAULT_R0_SOLAR_RADII,
    gamma_sigma: float = DEFAULT_GAMMA_SIGMA,
    solar_wind_speed_sigma_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_SIGMA_M_S,
    speed_sigma_m_s: float | None = None,
    half_width_sigma_deg: float = DEFAULT_HALF_WIDTH_SIGMA_DEG,
    ensemble_members: int = DEFAULT_ENSEMBLE_MEMBERS,
    seed: int | None = DEFAULT_RNG_SEED,
) -> DbemResult:
    """Run the deterministic analytic drag-based ensemble fallback.

    Inputs use the Stage 2 contract: CME speed and background solar wind speed
    are in m/s, angles in degrees, and times are timezone-aware UTC. ``gamma``
    follows the DBEM/Vršnak convention (e.g. 0.1; internally scaled by 1e-7 to
    km^-1). All output arrival times are UTC datetimes and ``arrival_speed`` is
    in m/s.
    """

    (
        start,
        speed_m_s,
        half_width,
        wind_m_s,
        gamma_value,
        r0_radii,
    ) = _validate_common_inputs(
        cme_start_time=cme_start_time,
        cme_speed_m_s=cme_speed_m_s,
        half_width_deg=half_width_deg,
        solar_wind_speed_m_s=solar_wind_speed_m_s,
        gamma=gamma,
        r0_solar_radii=r0_solar_radii,
        ensemble_members=ensemble_members,
        seed=seed,
    )
    cme_lon = _finite_float(cme_longitude_deg, "cme_longitude_deg")
    target_lon = _finite_float(target_longitude_deg, "target_longitude_deg")
    distance_au = _finite_float(target_distance_au, "target_distance_au")
    if distance_au <= 0:
        raise DbemInputError(f"target_distance_au must be positive, got {distance_au}")
    _, target_name = _normalize_target(target)

    gamma_sigma_value = _non_negative_sigma(gamma_sigma, "gamma_sigma")
    wind_sigma_value = _non_negative_sigma(solar_wind_speed_sigma_m_s, "solar_wind_speed_sigma_m_s")
    half_width_sigma_value = _non_negative_sigma(half_width_sigma_deg, "half_width_sigma_deg")
    if speed_sigma_m_s is None:
        speed_sigma_value = speed_m_s * DEFAULT_SPEED_SIGMA_FRACTION
    else:
        speed_sigma_value = _non_negative_sigma(speed_sigma_m_s, "speed_sigma_m_s")

    rng = np.random.default_rng(seed)
    count = ensemble_members

    speed_samples = speed_m_s + speed_sigma_value * rng.standard_normal(count)
    speed_samples = np.clip(speed_samples, 1000.0, None)  # at least 1 km/s
    half_width_samples = half_width + half_width_sigma_value * rng.standard_normal(count)
    half_width_samples = np.clip(half_width_samples, 0.1, 89.0)
    wind_samples = wind_m_s + wind_sigma_value * rng.standard_normal(count)
    wind_samples = np.clip(wind_samples, 0.0, None)
    gamma_samples = gamma_value + gamma_sigma_value * rng.standard_normal(count)
    gamma_samples = np.clip(gamma_samples, 0.0, None)

    angular_offset = _wrap_angle_deg(cme_lon - target_lon)
    hits = np.abs(angular_offset) <= half_width_samples
    effective_phi = np.where(hits, angular_offset, 0.0)
    cone = _cone_factor(np.asarray(effective_phi), half_width_samples)

    r0_km = cone * r0_radii * SOLAR_RADIUS_KM
    v0_kms = cone * speed_samples / 1000.0
    wind_kms = wind_samples / 1000.0
    gamma_km_inv = gamma_samples * DRAG_GAMMA_KM_SCALE
    target_radius_km = distance_au * AU_KM

    transit_seconds = _solve_transit_times_seconds(
        r0_km=r0_km,
        v0_kms=v0_kms,
        wind_kms=wind_kms,
        gamma_km_inv=gamma_km_inv,
        target_radius_km=target_radius_km,
    )
    arrival_speeds_kms = _arrival_speed_kms(
        transit_seconds,
        v0_kms=v0_kms,
        wind_kms=wind_kms,
        gamma_km_inv=gamma_km_inv,
    )
    start_epoch = start.timestamp()
    arrival_epochs = start_epoch + transit_seconds

    # Match DBEM statistics: hit members determine the arrival distribution.
    sample_mask = hits if np.any(hits) else np.ones(count, dtype=bool)
    selected_epochs = arrival_epochs[sample_mask]
    selected_speeds_m_s = arrival_speeds_kms[sample_mask] * 1000.0
    p10_epoch, median_epoch, p90_epoch = np.percentile(selected_epochs, [10.0, 50.0, 90.0])
    speed_p10, speed_median, speed_p90 = np.percentile(selected_speeds_m_s, [10.0, 50.0, 90.0])

    probability = float(np.mean(hits))
    caveats = [
        "Analytic drag-based ensemble fallback (Vršnak 2013 DBM formulation); "
        "this is an ensemble estimate, not a full MHD simulation like ENLIL.",
        "Fallback propagates a single DONKI CME analysis with assumed normal "
        "uncertainties for speed, half-width, solar wind, and gamma.",
    ]
    if not np.any(hits):
        caveats.append(
            "No ensemble member geometrically hits the target; arrival percentiles "
            "are conditional on-axis diagnostics and arrival_probability is 0."
        )

    return DbemResult(
        arrival_p10=_epoch_to_utc(p10_epoch),
        arrival_median=_epoch_to_utc(median_epoch),
        arrival_p90=_epoch_to_utc(p90_epoch),
        arrival_speed=float(speed_median),
        arrival_probability=probability,
        ensemble_members=count,
        arrival_speed_p10=float(speed_p10),
        arrival_speed_p90=float(speed_p90),
        method=ANALYTIC_METHOD,
        model=ANALYTIC_MODEL,
        model_version=ANALYTIC_MODEL_VERSION,
        target=target_name,
        cme_start_time=start,
        caveats=caveats,
    )


# ---------------------------------------------------------------------------
# External DBEM input writer / output parsers
# ---------------------------------------------------------------------------


def _format_float(value: float) -> str:
    return f"{float(value):.10g}"


def write_dbem_inputs(
    input_dir: str | Path,
    *,
    cme_start_time: datetime,
    cme_speed_m_s: float,
    half_width_deg: float,
    solar_wind_speed_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_M_S,
    gamma: float = DEFAULT_GAMMA,
    gamma_sigma: float = DEFAULT_GAMMA_SIGMA,
    solar_wind_speed_sigma_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_SIGMA_M_S,
    r0_solar_radii: float = DEFAULT_R0_SOLAR_RADII,
    target: str | int = "Earth",
    cme_longitude_deg: float = 0.0,
    cme_latitude_deg: float = 0.0,
    cme_id: int = 1,
) -> tuple[Path, Path]:
    """Write ``CME_input.csv`` and ``model_input.txt`` for upstream DBEM.

    Upstream DBEM consumes km/s and writes ``YYYY-MM-DD HH:MM`` CME times, so
    this boundary converts from the Stage 2 m/s contract. Returns the CSV and
    model-input paths.
    """

    (
        start,
        speed_m_s,
        half_width,
        wind_m_s,
        gamma_value,
        r0,
    ) = _validate_common_inputs(
        cme_start_time=cme_start_time,
        cme_speed_m_s=cme_speed_m_s,
        half_width_deg=half_width_deg,
        solar_wind_speed_m_s=solar_wind_speed_m_s,
        gamma=gamma,
        r0_solar_radii=r0_solar_radii,
    )
    gamma_err = _non_negative_sigma(gamma_sigma, "gamma_sigma")
    wind_err_m_s = _non_negative_sigma(solar_wind_speed_sigma_m_s, "solar_wind_speed_sigma_m_s")
    longitude = _finite_float(cme_longitude_deg, "cme_longitude_deg")
    latitude = _finite_float(cme_latitude_deg, "cme_latitude_deg")
    target_code, _ = _normalize_target(target)

    directory = Path(input_dir)
    directory.mkdir(parents=True, exist_ok=True)
    csv_path = directory / "CME_input.csv"
    model_path = directory / "model_input.txt"

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ID", "", "lat", "phi_CME", "omega", "v0"])
        writer.writerow(
            [
                int(cme_id),
                start.strftime("%Y-%m-%d %H:%M:%S"),
                _format_float(latitude),
                _format_float(longitude),
                _format_float(half_width),
                _format_float(speed_m_s / 1000.0),
            ]
        )

    model_lines = [
        f"gamma = {_format_float(gamma_value)}",
        f"gamma_err = {_format_float(gamma_err)}",
        f"wc = {_format_float(wind_m_s / 1000.0)}",
        f"wc_err = {_format_float(wind_err_m_s / 1000.0)}",
        f"R0 = {_format_float(r0)}",
        f"htarget = {target_code}",
    ]
    model_path.write_text("\n".join(model_lines) + "\n", encoding="utf-8")
    return csv_path, model_path


def parse_dbem_model_input(path: str | Path) -> dict[str, float | int]:
    """Parse an upstream DBEM ``model_input.txt`` file."""

    source = Path(path)
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise DbemParseError(f"Cannot read DBEM model input {source}: {exc}") from exc

    parsed: dict[str, float | int] = {}
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        if "=" not in line:
            raise DbemParseError(
                f"{source}:{line_number}: expected 'key = value', got {raw_line!r}"
            )
        key, value = (part.strip() for part in line.split("=", 1))
        if not key:
            raise DbemParseError(f"{source}:{line_number}: empty key")
        try:
            if key == "htarget":
                parsed[key] = int(value)
            else:
                parsed[key] = float(value)
        except ValueError as exc:
            raise DbemParseError(
                f"{source}:{line_number}: invalid value for {key!r}: {value!r}"
            ) from exc

    required = {"gamma", "gamma_err", "wc", "wc_err", "R0", "htarget"}
    missing = sorted(required - parsed.keys())
    if missing:
        raise DbemParseError(f"{source}: missing DBEM model inputs: {', '.join(missing)}")
    return parsed


def _parse_token_datetime(token: str, *, context: str) -> datetime:
    text = token.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise DbemParseError(f"{context}: invalid timestamp {token!r}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_ensemble_runs(path: str | Path) -> list[DbemEnsembleRun]:
    """Parse upstream ``OUTPUT/ensemble_runs.txt`` rows."""

    source = Path(path)
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise DbemParseError(f"Cannot read DBEM ensemble runs {source}: {exc}") from exc

    runs: list[DbemEnsembleRun] = []
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        tokens = line.split()
        if line_number == 1 and tokens and tokens[0].lower() in {"tt_h", "transit_hours"}:
            continue
        if len(tokens) < 12:
            raise DbemParseError(
                f"{source}:{line_number}: expected 12 ensemble_runs columns, got {len(tokens)}"
            )
        context = f"{source}:{line_number}"
        try:
            transit_hours = float(tokens[0])
            arrival_time = _parse_token_datetime(tokens[1], context=context)
            arrival_speed_kms = float(tokens[2])
            hit_value = float(tokens[5])
            cme_start_time = _parse_token_datetime(tokens[6], context=context)
            initial_speed_kms = float(tokens[7])
            gamma = float(tokens[8])
            solar_wind_speed_kms = float(tokens[9])
            half_width_deg = float(tokens[10])
            longitude_deg = float(tokens[11])
        except (ValueError, IndexError) as exc:
            raise DbemParseError(f"{context}: malformed ensemble_runs row: {exc}") from exc
        numeric_values = (
            transit_hours,
            arrival_speed_kms,
            hit_value,
            initial_speed_kms,
            gamma,
            solar_wind_speed_kms,
            half_width_deg,
            longitude_deg,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            raise DbemParseError(f"{context}: non-finite value in ensemble_runs row")
        runs.append(
            DbemEnsembleRun(
                transit_hours=transit_hours,
                arrival_time=arrival_time,
                arrival_speed_kms=arrival_speed_kms,
                hit_target=hit_value > 0.5,
                cme_start_time=cme_start_time,
                initial_speed_kms=initial_speed_kms,
                gamma=gamma,
                solar_wind_speed_kms=solar_wind_speed_kms,
                half_width_deg=half_width_deg,
                longitude_deg=longitude_deg,
            )
        )

    if not runs:
        raise DbemParseError(f"DBEM ensemble runs file {source} contains no usable rows")
    return runs


def parse_results_txt(path: str | Path) -> DbemResultsSummary:
    """Parse upstream ``OUTPUT/results.txt`` (header plus time/transit/speed rows)."""

    source = Path(path)
    try:
        raw_lines = source.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise DbemParseError(f"Cannot read DBEM results {source}: {exc}") from exc
    lines = [line.strip() for line in raw_lines if line.strip()]
    if lines and "ci_down" in lines[0].lower():
        lines = lines[1:]
    if len(lines) < 3:
        raise DbemParseError(f"DBEM results file {source} needs arrival, transit, and speed rows")

    timestamps = _DATETIME_RE.findall(lines[0])
    if len(timestamps) < 3:
        raise DbemParseError(
            f"{source}: expected 3 arrival timestamps in results.txt, got {len(timestamps)}"
        )
    ci_down = _parse_token_datetime(timestamps[0], context=str(source))
    median = _parse_token_datetime(timestamps[1], context=str(source))
    ci_up = _parse_token_datetime(timestamps[2], context=str(source))

    def parse_three_floats(row: str, label: str) -> tuple[float, float, float]:
        matches = _NUMBER_RE.findall(row)
        if len(matches) < 3:
            raise DbemParseError(f"{source}: expected 3 {label} values, got {len(matches)}")
        values = tuple(float(item) for item in matches[:3])
        if not all(math.isfinite(value) for value in values):
            raise DbemParseError(f"{source}: non-finite {label} value")
        return values  # type: ignore[return-value]

    transit = parse_three_floats(lines[1], "transit-hour")
    speeds = parse_three_floats(lines[2], "arrival-speed")
    return DbemResultsSummary(
        ci_down=ci_down,
        median=median,
        ci_up=ci_up,
        transit_hours_ci_down=transit[0],
        transit_hours_median=transit[1],
        transit_hours_ci_up=transit[2],
        arrival_speed_kms_ci_down=speeds[0],
        arrival_speed_kms_median=speeds[1],
        arrival_speed_kms_ci_up=speeds[2],
    )


def _resolve_dbem_output_files(
    output_path: str | Path,
) -> tuple[Path | None, Path | None]:
    base = Path(output_path)
    if base.is_file():
        if base.name == "results.txt":
            ensemble = base.parent / "ensemble_runs.txt"
            return base, ensemble if ensemble.is_file() else None
        if base.name == "ensemble_runs.txt":
            results = base.parent / "results.txt"
            return results if results.is_file() else None, base
        raise DbemParseError(f"Expected results.txt or ensemble_runs.txt, got {base.name!r}")

    for candidate in (base, base / "OUTPUT"):
        results_path = candidate / "results.txt"
        ensemble_path = candidate / "ensemble_runs.txt"
        results_file = results_path if results_path.is_file() else None
        ensemble_file = ensemble_path if ensemble_path.is_file() else None
        if results_file is not None or ensemble_file is not None:
            return results_file, ensemble_file
    raise DbemParseError(f"No DBEM results.txt or ensemble_runs.txt found under {output_path}")


def parse_dbem_results(
    output_path: str | Path,
    *,
    target: str = "Earth",
    arrival_probability: float | None = None,
    ensemble_members: int | None = None,
    caveats: Sequence[str] = (),
) -> DbemResult:
    """Parse upstream DBEM output files into the typed Stage 2 result.

    When ``ensemble_runs.txt`` is available, percentiles and arrival probability
    are computed directly from hit-target ensemble members. ``results.txt`` is
    also parsed when present; if the ensemble file is absent it is used as the
    fallback source (mapping DBEM's 95% CI bounds to p10/p90 as an approximation,
    with a caveat). All output speeds are normalized to m/s and times to UTC.
    """

    results_file, ensemble_file = _resolve_dbem_output_files(output_path)
    summary: DbemResultsSummary | None = None
    if results_file is not None:
        summary = parse_results_txt(results_file)

    parsed_caveats = list(caveats)
    if ensemble_file is not None:
        runs = parse_ensemble_runs(ensemble_file)
        hits = [run for run in runs if run.hit_target]
        sample = hits if hits else runs
        epochs = np.asarray([run.arrival_time.timestamp() for run in sample])
        speeds_m_s = np.asarray([run.arrival_speed_kms * 1000.0 for run in sample])
        p10_epoch, median_epoch, p90_epoch = np.percentile(epochs, [10.0, 50.0, 90.0])
        speed_p10, speed_median, speed_p90 = np.percentile(speeds_m_s, [10.0, 50.0, 90.0])
        probability = len(hits) / len(runs)
        if not hits:
            parsed_caveats.append(
                "No ensemble member hit the target; arrival percentiles come from "
                "non-hitting members and arrival_probability is 0."
            )
        if results_file is None:
            parsed_caveats.append(
                "Parsed from ensemble_runs.txt only; results.txt was not present."
            )
        return DbemResult(
            arrival_p10=_epoch_to_utc(p10_epoch),
            arrival_median=_epoch_to_utc(median_epoch),
            arrival_p90=_epoch_to_utc(p90_epoch),
            arrival_speed=float(speed_median),
            arrival_probability=probability,
            ensemble_members=len(runs),
            arrival_speed_p10=float(speed_p10),
            arrival_speed_p90=float(speed_p90),
            method=EXTERNAL_METHOD,
            model=EXTERNAL_MODEL,
            model_version=EXTERNAL_MODEL_VERSION,
            target=target,
            cme_start_time=runs[0].cme_start_time,
            caveats=parsed_caveats,
        )

    if summary is None:  # pragma: no cover - guarded by resolver
        raise DbemParseError(f"No DBEM results found under {output_path}")

    p10 = summary.ci_down
    p90 = summary.ci_up
    if p10 > summary.median:
        parsed_caveats.append(
            "DBEM results.txt ci_down was later than median; clamped p10 to median."
        )
        p10 = summary.median
    if p90 < summary.median:
        parsed_caveats.append(
            "DBEM results.txt ci_up was earlier than median (upstream DBEM-0.46b "
            "results.txt timestamp bug); clamped p90 to median."
        )
        p90 = summary.median
    if arrival_probability is None:
        parsed_caveats.append(
            "results.txt has no arrival probability; assumed 1.0 because upstream "
            "DBEM only writes results.txt when at least one member hit."
        )
        probability_value = 1.0
    else:
        probability_value = _finite_float(arrival_probability, "arrival_probability")
        if not 0.0 <= probability_value <= 1.0:
            raise DbemInputError(f"arrival_probability must be in [0, 1], got {probability_value}")
    if ensemble_members is None:
        parsed_caveats.append(
            "results.txt has no member count; set ensemble_members=1 as a placeholder."
        )
        member_count = 1
    else:
        if (
            isinstance(ensemble_members, bool)
            or not isinstance(ensemble_members, int)
            or ensemble_members < 1
        ):
            raise DbemInputError(
                f"ensemble_members must be a positive integer, got {ensemble_members!r}"
            )
        member_count = ensemble_members
    parsed_caveats.append(
        "Parsed from results.txt only; p10/p90 are mapped from DBEM 95% CI bounds "
        "and median arrival speed is used for arrival_speed."
    )
    return DbemResult(
        arrival_p10=p10,
        arrival_median=summary.median,
        arrival_p90=p90,
        arrival_speed=summary.arrival_speed_kms_median * 1000.0,
        arrival_probability=probability_value,
        ensemble_members=member_count,
        arrival_speed_p10=summary.arrival_speed_kms_ci_down * 1000.0,
        arrival_speed_p90=summary.arrival_speed_kms_ci_up * 1000.0,
        method=EXTERNAL_METHOD,
        model=EXTERNAL_MODEL,
        model_version=EXTERNAL_MODEL_VERSION,
        target=target,
        caveats=parsed_caveats,
    )


def find_dbem_root(dbem_root: str | Path | None = None) -> Path | None:
    """Locate an external DBEM checkout, returning ``None`` if unavailable."""

    candidates: list[Path] = []
    if dbem_root is not None:
        candidates.append(Path(dbem_root).expanduser())
    for env_name in ("SOPHON_DBEM_ROOT", "DBEM_ROOT"):
        env_value = os.environ.get(env_name)
        if env_value:
            candidates.append(Path(env_value).expanduser())
    for candidate in candidates:
        path = candidate.resolve()
        if path.is_file() and path.name == "dbem.py":
            path = path.parent
        if (path / "dbem.py").is_file():
            return path
    return None


def run_external_dbem(
    dbem_root: str | Path | None = None,
    *,
    cme_start_time: datetime,
    cme_speed_m_s: float,
    half_width_deg: float,
    solar_wind_speed_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_M_S,
    gamma: float = DEFAULT_GAMMA,
    gamma_sigma: float = DEFAULT_GAMMA_SIGMA,
    solar_wind_speed_sigma_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_SIGMA_M_S,
    r0_solar_radii: float = DEFAULT_R0_SOLAR_RADII,
    target: str | int = "Earth",
    cme_longitude_deg: float = 0.0,
    cme_latitude_deg: float = 0.0,
    timeout_seconds: float = 300.0,
) -> DbemResult:
    """Write inputs, execute an installed DBEM checkout, and parse its outputs."""

    root = find_dbem_root(dbem_root)
    if root is None:
        raise DbemUnavailableError(
            "External DBEM checkout not found. Pass dbem_root=... or set "
            "SOPHON_DBEM_ROOT/DBEM_ROOT to a directory containing dbem.py."
        )
    target_code, target_name = _normalize_target(target)
    del target_code  # validated by _normalize_target; writer computes the code again
    input_dir = root / "INPUT"
    output_dir = root / "OUTPUT"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_dbem_inputs(
        input_dir,
        cme_start_time=cme_start_time,
        cme_speed_m_s=cme_speed_m_s,
        half_width_deg=half_width_deg,
        solar_wind_speed_m_s=solar_wind_speed_m_s,
        gamma=gamma,
        gamma_sigma=gamma_sigma,
        solar_wind_speed_sigma_m_s=solar_wind_speed_sigma_m_s,
        r0_solar_radii=r0_solar_radii,
        target=target_name,
        cme_longitude_deg=cme_longitude_deg,
        cme_latitude_deg=cme_latitude_deg,
    )

    # Avoid parsing stale outputs if upstream exits early (for example 0 hits).
    for stale in ("results.txt", "ensemble_runs.txt"):
        (output_dir / stale).unlink(missing_ok=True)

    env = os.environ.copy()
    env.setdefault("MPLBACKEND", "Agg")
    try:
        completed = subprocess.run(
            [sys.executable, "dbem.py"],
            cwd=root,
            input="y\n",
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise DbemExecutionError(
            f"External DBEM timed out after {timeout_seconds} seconds at {root}"
        ) from exc
    except OSError as exc:
        raise DbemExecutionError(f"Could not execute external DBEM at {root}: {exc}") from exc
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout or "").strip()[-1000:]
        raise DbemExecutionError(
            f"External DBEM at {root} exited with code {completed.returncode}: {tail}"
        )

    return parse_dbem_results(output_dir, target=target_name)


def run_dbem(
    cme_start_time: datetime,
    cme_speed_m_s: float,
    half_width_deg: float,
    solar_wind_speed_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_M_S,
    gamma: float = DEFAULT_GAMMA,
    *,
    cme_longitude_deg: float = 0.0,
    cme_latitude_deg: float = 0.0,
    target: str | int = "Earth",
    target_longitude_deg: float = 0.0,
    target_distance_au: float = 1.0,
    r0_solar_radii: float = DEFAULT_R0_SOLAR_RADII,
    gamma_sigma: float = DEFAULT_GAMMA_SIGMA,
    solar_wind_speed_sigma_m_s: float = DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_SIGMA_M_S,
    speed_sigma_m_s: float | None = None,
    half_width_sigma_deg: float = DEFAULT_HALF_WIDTH_SIGMA_DEG,
    ensemble_members: int = DEFAULT_ENSEMBLE_MEMBERS,
    seed: int | None = DEFAULT_RNG_SEED,
    dbem_root: str | Path | None = None,
    force_analytic: bool = False,
    timeout_seconds: float = 300.0,
) -> DbemResult:
    """Run external DBEM when configured, otherwise use the analytic fallback."""

    root = None if force_analytic else find_dbem_root(dbem_root)
    failure_reason: str | None = None
    if root is not None:
        try:
            return run_external_dbem(
                root,
                cme_start_time=cme_start_time,
                cme_speed_m_s=cme_speed_m_s,
                half_width_deg=half_width_deg,
                solar_wind_speed_m_s=solar_wind_speed_m_s,
                gamma=gamma,
                gamma_sigma=gamma_sigma,
                solar_wind_speed_sigma_m_s=solar_wind_speed_sigma_m_s,
                r0_solar_radii=r0_solar_radii,
                target=target,
                cme_longitude_deg=cme_longitude_deg,
                cme_latitude_deg=cme_latitude_deg,
                timeout_seconds=timeout_seconds,
            )
        except (DbemExecutionError, DbemParseError) as exc:
            failure_reason = str(exc)

    result = run_analytic_dbem(
        cme_start_time,
        cme_speed_m_s,
        half_width_deg,
        solar_wind_speed_m_s=solar_wind_speed_m_s,
        gamma=gamma,
        cme_longitude_deg=cme_longitude_deg,
        target_longitude_deg=target_longitude_deg,
        target=target,
        target_distance_au=target_distance_au,
        r0_solar_radii=r0_solar_radii,
        gamma_sigma=gamma_sigma,
        solar_wind_speed_sigma_m_s=solar_wind_speed_sigma_m_s,
        speed_sigma_m_s=speed_sigma_m_s,
        half_width_sigma_deg=half_width_sigma_deg,
        ensemble_members=ensemble_members,
        seed=seed,
    )
    if failure_reason is not None:
        result = result.model_copy(
            update={
                "caveats": [
                    *result.caveats,
                    f"External DBEM execution failed; used analytic fallback: {failure_reason}",
                ]
            }
        )
    return result


__all__ = [
    "ANALYTIC_METHOD",
    "ANALYTIC_MODEL",
    "ANALYTIC_MODEL_VERSION",
    "AU_IN_SOLAR_RADII",
    "AU_KM",
    "DBEM_CODE_TARGETS",
    "DBEM_TARGET_CODES",
    "DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_M_S",
    "DEFAULT_BACKGROUND_SOLAR_WIND_SPEED_SIGMA_M_S",
    "DEFAULT_ENSEMBLE_MEMBERS",
    "DEFAULT_GAMMA",
    "DEFAULT_GAMMA_SIGMA",
    "DEFAULT_HALF_WIDTH_SIGMA_DEG",
    "DEFAULT_R0_SOLAR_RADII",
    "DEFAULT_RNG_SEED",
    "DEFAULT_SPEED_SIGMA_FRACTION",
    "DRAG_GAMMA_KM_SCALE",
    "EXTERNAL_METHOD",
    "EXTERNAL_MODEL",
    "EXTERNAL_MODEL_VERSION",
    "SOLAR_RADIUS_KM",
    "DbemEnsembleRun",
    "DbemError",
    "DbemExecutionError",
    "DbemInputError",
    "DbemParseError",
    "DbemResult",
    "DbemResultsSummary",
    "DbemUnavailableError",
    "find_dbem_root",
    "parse_dbem_model_input",
    "parse_dbem_results",
    "parse_ensemble_runs",
    "parse_results_txt",
    "run_analytic_dbem",
    "run_dbem",
    "run_external_dbem",
    "write_dbem_inputs",
]
