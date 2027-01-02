"""Defensive parsing of DONKI CME records and their ENLIL estimates.

Stage 2 consumes published WSA-ENLIL estimates rather than running ENLIL. The
most convenient machine-readable source is the ``enlilList`` embedded in a DONKI
CME analysis (``cmeAnalyses[].enlilList[]``). DONKI records vary considerably
between events, so this module treats every field as optional and records what
was missing instead of raising ``KeyError``/``IndexError``.

Unit contract
-------------
DONKI reports CME ``speed`` in km/s. For the Stage 2 contract this module
normalizes speed to metres per second in ``ParsedCmeRecord.speed_m_s`` (and
``EnlilEstimate`` values remain in their DONKI units, i.e. Kp is unitless).
``ParsedCmeRecord.speed_kms`` is provided as a convenience for the API/report
layer, which may present the conventional km/s value. Callers should use
``speed_m_s`` when feeding physics code such as DBEM or combining arrival
windows.

Analysis selection
------------------
A DONKI CME record can contain several ``cmeAnalyses`` (different instruments or
manual reconstructions). We select the first analysis with
``isMostAccurate=true``. If several are flagged we take the first and add the
``multiple_most_accurate_analyses`` fallback flag. If none is flagged we fall
back to the first usable analysis and add ``analysis_selection_fallback`` so the
propagation combiner can lower confidence rather than silently trusting an
arbitrary reconstruction.

A missing, empty, or malformed ``enlilList`` is represented explicitly as
``enlil=None`` with ``enlil_available=False`` plus a machine-readable entry in
``fallback_flags`` and a human-readable ``warnings`` message.

This module is pure parsing: arrival-window combining belongs in the propagation
combiner. No network requests are made. An optional helper for archived ENLIL
``evo.l1.nc`` time series is provided at the bottom; it is never required for
the DONKI path or tests.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field

from sophon.schemas import SophonModel, UtcDatetime

DONKI_CME_URL = "https://api.nasa.gov/DONKI/CME"

_EARTH_LOCATION_NAMES = {"EARTH", "L1", "SOLARWIND", "EARTHL1"}


class EnlilParseError(ValueError):
    """Raised only when the top-level input is not a usable DONKI CME record."""


class EnlilArchiveError(RuntimeError):
    """Raised when an optional archived ENLIL netCDF file cannot be read."""


class EvoL1UnavailableError(EnlilArchiveError):
    """Raised when no optional netCDF backend (xarray/netCDF4) is installed."""


def _normalize_location(location: str | None) -> str | None:
    if location is None:
        return None
    return re.sub(r"[\s_-]+", "", location.strip().upper()) or None


class EnlilImpact(SophonModel):
    """One target in a DONKI ENLIL ``impactList`` entry."""

    location: str | None = None
    arrival_time: UtcDatetime | None = None
    is_earth_gb: bool | None = None
    is_most_accurate: bool | None = None
    link: str | None = None

    @property
    def normalized_location(self) -> str | None:
        """Canonicalized location used for fuzzy target lookup."""

        return _normalize_location(self.location)

    @property
    def is_earth(self) -> bool:
        return self.normalized_location in _EARTH_LOCATION_NAMES

    @property
    def location_name(self) -> str:
        return self.location or "unknown"


class EnlilEstimate(SophonModel):
    """Parsed fields from one DONKI ``enlilList`` object.

    ``estimated_shock_arrival_time`` is normalized to timezone-aware UTC. Kp
    fields are unitless DONKI estimates (``kp_90``, ``kp_135``, ``kp_180`` are
    the 90/135/180 degree ENLIL cone integrations).
    """

    estimated_shock_arrival_time: UtcDatetime | None = None
    kp_90: float | None = None
    kp_135: float | None = None
    kp_180: float | None = None
    impact_list: list[EnlilImpact] = Field(default_factory=list)
    enlil_id: str | None = None
    model_completion_time: UtcDatetime | None = None
    estimated_duration: float | None = None
    is_earth_gb: bool | None = None
    link: str | None = None

    @property
    def impacts(self) -> list[EnlilImpact]:
        """Alias for ``impact_list``."""

        return self.impact_list

    @property
    def shock_arrival_time(self) -> datetime | None:
        """Alias for ``estimated_shock_arrival_time``."""

        return self.estimated_shock_arrival_time

    @property
    def impact_locations(self) -> list[str]:
        return [impact.location for impact in self.impact_list if impact.location]

    def impact_for(self, location: str) -> EnlilImpact | None:
        """Return the first impact matching a body name (Earth/STEREO-A/etc.)."""

        wanted = _normalize_location(location)
        if wanted is None:
            return None
        for impact in self.impact_list:
            if impact.normalized_location == wanted:
                return impact
        return None

    @property
    def earth_impact(self) -> EnlilImpact | None:
        for impact in self.impact_list:
            if impact.is_earth:
                return impact
        return None


class ParsedCmeRecord(SophonModel):
    """Normalized view of a DONKI CME record plus ENLIL estimate, if present.

    The canonical Stage 2 speed is ``speed_m_s``. ``speed_kms`` is exposed for
    display/API convenience only. ``fallback_flags`` carries machine-readable
    reasons the propagation combiner should reduce confidence; ``warnings`` and
    ``missing_fields`` carry the human-readable audit context.
    """

    activity_id: str | None = None
    start_time: UtcDatetime | None = None
    source_location: str | None = None
    active_region_num: int | None = None

    speed_m_s: float | None = None
    half_angle_deg: float | None = None
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    analysis_time: UtcDatetime | None = None

    linked_events: list[str] = Field(default_factory=list)

    analysis_index: int | None = None
    analysis_count: int = 0
    is_most_accurate: bool | None = None
    analysis_selection_fallback: bool = False

    enlil: EnlilEstimate | None = None
    enlil_available: bool = False

    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    fallback_flags: list[str] = Field(default_factory=list)

    @property
    def speed_kms(self) -> float | None:
        """Display/API convenience; the stage contract is ``speed_m_s``."""

        if self.speed_m_s is None:
            return None
        return self.speed_m_s / 1000.0

    @property
    def speed(self) -> float | None:
        """Alias for the canonical normalized ``speed_m_s``."""

        return self.speed_m_s

    @property
    def halfAngle(self) -> float | None:
        return self.half_angle_deg

    @property
    def latitude(self) -> float | None:
        return self.latitude_deg

    @property
    def longitude(self) -> float | None:
        return self.longitude_deg

    @property
    def startTime(self) -> datetime | None:
        return self.start_time

    @property
    def linkedEvents(self) -> list[str]:
        return self.linked_events

    @property
    def reduced_confidence(self) -> bool:
        """True when the combiner should widen uncertainty / lower confidence."""

        return bool(self.fallback_flags) or not self.enlil_available

    @property
    def confidence_reasons(self) -> list[str]:
        """Machine-readable reason codes for reduced confidence."""

        reasons = list(self.fallback_flags)
        if not self.enlil_available and "missing_enlil_list" not in reasons:
            reasons.append("missing_enlil_list")
        return reasons


class _ParseContext:
    def __init__(self) -> None:
        self.missing_fields: list[str] = []
        self.warnings: list[str] = []
        self.fallback_flags: list[str] = []

    def missing(self, field_name: str) -> None:
        if field_name not in self.missing_fields:
            self.missing_fields.append(field_name)

    def flag(self, code: str) -> None:
        if code not in self.fallback_flags:
            self.fallback_flags.append(code)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)


def _coerce_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
    return None


def _parse_datetime(
    value: Any,
    field_name: str,
    ctx: _ParseContext,
    *,
    record_missing: bool = True,
) -> datetime | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if record_missing:
            ctx.missing(field_name)
        return None

    parsed: datetime | None = None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            ctx.warn(f"Ignoring unparseable timestamp {field_name}={value!r}")
            return None
    else:
        ctx.warn(f"Ignoring non-string timestamp {field_name}={value!r}")
        return None

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _parse_float(
    value: Any,
    field_name: str,
    ctx: _ParseContext,
    *,
    non_negative: bool = False,
    record_missing: bool = True,
) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if record_missing:
            ctx.missing(field_name)
        return None
    if isinstance(value, bool):
        ctx.warn(f"Ignoring boolean numeric field {field_name}={value!r}")
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        ctx.warn(f"Ignoring non-numeric field {field_name}={value!r}")
        return None
    if not math.isfinite(number):
        ctx.warn(f"Ignoring non-finite field {field_name}={value!r}")
        return None
    if non_negative and number < 0:
        ctx.warn(f"Ignoring negative field {field_name}={value!r}")
        return None
    return number


def _parse_int(value: Any, field_name: str, ctx: _ParseContext) -> int | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        ctx.warn(f"Ignoring boolean integer field {field_name}={value!r}")
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            as_float = float(value)
        except (TypeError, ValueError):
            ctx.warn(f"Ignoring non-integer field {field_name}={value!r}")
            return None
        if math.isfinite(as_float) and as_float.is_integer():
            return int(as_float)
        ctx.warn(f"Ignoring non-integer field {field_name}={value!r}")
        return None


def _parse_optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_linked_events(raw: Any, ctx: _ParseContext) -> list[str]:
    if raw is None:
        ctx.missing("linkedEvents")
        return []
    if isinstance(raw, Mapping):
        ctx.warn("linkedEvents was an object rather than a list; wrapping it")
        raw = [raw]
    if not isinstance(raw, list):
        ctx.warn(f"Ignoring malformed linkedEvents={raw!r}")
        return []

    linked: list[str] = []
    for index, item in enumerate(raw):
        if isinstance(item, Mapping):
            activity_id = item.get("activityID", item.get("activityId"))
            text = _parse_optional_text(activity_id)
        elif isinstance(item, str):
            text = _parse_optional_text(item)
        else:
            text = None
        if text is None:
            ctx.warn(f"Ignoring linkedEvents[{index}] without an activityID")
            continue
        if text not in linked:
            linked.append(text)
    return linked


def _parse_impact(raw: Any, index: int, ctx: _ParseContext) -> EnlilImpact | None:
    if not isinstance(raw, Mapping):
        ctx.warn(f"Ignoring non-object impactList[{index}]={raw!r}")
        return None
    location = _parse_optional_text(raw.get("location"))
    arrival_time = _parse_datetime(
        raw.get("arrivalTime"),
        f"impactList[{index}].arrivalTime",
        ctx,
        record_missing=False,
    )
    if location is None and arrival_time is None:
        ctx.warn(f"Ignoring empty impactList[{index}] entry")
        return None
    return EnlilImpact(
        location=location,
        arrival_time=arrival_time,
        is_earth_gb=_coerce_bool(raw.get("isEarthGB")),
        is_most_accurate=_coerce_bool(raw.get("isMostAccurate")),
        link=_parse_optional_text(raw.get("link")),
    )


def _parse_enlil_entry(raw: Any, ctx: _ParseContext) -> EnlilEstimate:
    shock_time = _parse_datetime(
        raw.get("estimatedShockArrivalTime"),
        "estimatedShockArrivalTime",
        ctx,
    )
    if shock_time is None:
        ctx.flag("missing_enlil_shock_arrival")

    kp_values: dict[str, float | None] = {}
    for key in ("kp_90", "kp_135", "kp_180"):
        kp_values[key] = _parse_float(
            raw.get(key),
            key,
            ctx,
            record_missing=False,
        )

    raw_impacts = raw.get("impactList")
    impacts: list[EnlilImpact] = []
    if raw_impacts is None:
        pass
    elif isinstance(raw_impacts, Mapping):
        ctx.warn("impactList was an object rather than a list; wrapping it")
        raw_impacts = [raw_impacts]
    if isinstance(raw_impacts, list):
        for index, entry in enumerate(raw_impacts):
            impact = _parse_impact(entry, index, ctx)
            if impact is not None:
                impacts.append(impact)
    elif raw_impacts is not None:
        ctx.warn(f"Ignoring malformed impactList={raw_impacts!r}")

    return EnlilEstimate(
        estimated_shock_arrival_time=shock_time,
        kp_90=kp_values["kp_90"],
        kp_135=kp_values["kp_135"],
        kp_180=kp_values["kp_180"],
        impact_list=impacts,
        enlil_id=_parse_optional_text(raw.get("enlilID")),
        model_completion_time=_parse_datetime(
            raw.get("modelCompletionTime"),
            "modelCompletionTime",
            ctx,
            record_missing=False,
        ),
        estimated_duration=_parse_float(
            raw.get("estimatedDuration"),
            "estimatedDuration",
            ctx,
            non_negative=True,
            record_missing=False,
        ),
        is_earth_gb=_coerce_bool(raw.get("isEarthGB")),
        link=_parse_optional_text(raw.get("link")),
    )


def _parse_enlil_list(raw: Any, ctx: _ParseContext) -> EnlilEstimate | None:
    if raw is None:
        ctx.missing("enlilList")
        ctx.flag("missing_enlil_list")
        ctx.warn("CME analysis has no enlilList; ENLIL estimate unavailable")
        return None

    if isinstance(raw, Mapping):
        ctx.warn("enlilList was an object rather than a list; treating it as one entry")
        entries: list[Any] = [raw]
    elif isinstance(raw, list):
        entries = raw
    else:
        ctx.missing("enlilList")
        ctx.flag("invalid_enlil_list")
        ctx.warn(f"Ignoring malformed enlilList={raw!r}")
        return None

    if not entries:
        ctx.missing("enlilList")
        ctx.flag("empty_enlil_list")
        ctx.warn("CME analysis has an empty enlilList; ENLIL estimate unavailable")
        return None

    valid_entries = [
        (index, entry) for index, entry in enumerate(entries) if isinstance(entry, Mapping)
    ]
    if not valid_entries:
        ctx.missing("enlilList")
        ctx.flag("invalid_enlil_list")
        ctx.warn("enlilList contained no usable objects")
        return None
    if len(valid_entries) > 1:
        ctx.flag("multiple_enlil_runs")
        ctx.warn(
            f"enlilList has {len(valid_entries)} runs; using the first entry "
            f"(index {valid_entries[0][0]})"
        )
    if len(valid_entries) != len(entries):
        ctx.warn("Ignoring malformed non-object entries in enlilList")

    return _parse_enlil_entry(valid_entries[0][1], ctx)


def _select_analysis(
    raw_analyses: Any,
    ctx: _ParseContext,
) -> tuple[int | None, Mapping[str, Any] | None, int, bool, bool | None]:
    if raw_analyses is None:
        ctx.missing("cmeAnalyses")
        ctx.flag("missing_cme_analyses")
        ctx.warn("CME record has no cmeAnalyses")
        return None, None, 0, False, None

    if isinstance(raw_analyses, Mapping):
        ctx.warn("cmeAnalyses was an object rather than a list; wrapping it")
        entries: list[Any] = [raw_analyses]
    elif isinstance(raw_analyses, list):
        entries = raw_analyses
    else:
        ctx.missing("cmeAnalyses")
        ctx.flag("invalid_cme_analyses")
        ctx.warn(f"Ignoring malformed cmeAnalyses={raw_analyses!r}")
        return None, None, 0, False, None

    analysis_count = len(entries)
    valid = [(index, entry) for index, entry in enumerate(entries) if isinstance(entry, Mapping)]
    if len(valid) != len(entries):
        ctx.warn("Ignoring malformed non-object entries in cmeAnalyses")
    if not valid:
        ctx.missing("cmeAnalyses")
        ctx.flag("missing_cme_analyses")
        ctx.warn("CME record has no usable cmeAnalyses entries")
        return None, None, analysis_count, False, None

    flagged = [
        (index, entry)
        for index, entry in valid
        if _coerce_bool(entry.get("isMostAccurate")) is True
    ]
    if flagged:
        selected_index, selected = flagged[0]
        if len(flagged) > 1:
            ctx.flag("multiple_most_accurate_analyses")
            ctx.warn(
                f"Multiple cmeAnalyses have isMostAccurate=true; using first flagged "
                f"analysis at index {selected_index}"
            )
        return selected_index, selected, analysis_count, False, True

    selected_index, selected = valid[0]
    selected_flag = _coerce_bool(selected.get("isMostAccurate"))
    ctx.flag("analysis_selection_fallback")
    ctx.warn(
        f"No cmeAnalysis has isMostAccurate=true; falling back to the first usable "
        f"analysis at index {selected_index}"
    )
    return selected_index, selected, analysis_count, True, selected_flag


def parse_cme_record(record: Mapping[str, Any]) -> ParsedCmeRecord:
    """Parse one DONKI CME record defensively.

    Only a non-mapping top-level value raises :class:`EnlilParseError`. Missing
    or malformed nested fields are downgraded to ``None``/empty values plus a
    warning and, where relevant, a fallback flag.
    """

    if not isinstance(record, Mapping):
        raise EnlilParseError(
            f"DONKI CME record must be a JSON object/mapping, got {type(record).__name__}"
        )

    ctx = _ParseContext()

    activity_id = _parse_optional_text(record.get("activityID", record.get("activityId")))
    if activity_id is None:
        ctx.missing("activityID")

    start_time = _parse_datetime(record.get("startTime"), "startTime", ctx)
    if start_time is None and "startTime" in ctx.missing_fields:
        ctx.flag("missing_cme_start_time")

    source_location = _parse_optional_text(record.get("sourceLocation"))
    active_region_num = _parse_int(record.get("activeRegionNum"), "activeRegionNum", ctx)
    linked_events = _parse_linked_events(record.get("linkedEvents"), ctx)

    (
        analysis_index,
        selected,
        analysis_count,
        selection_fallback,
        selected_is_most_accurate,
    ) = _select_analysis(record.get("cmeAnalyses"), ctx)

    speed_m_s: float | None = None
    half_angle_deg: float | None = None
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    analysis_time: datetime | None = None
    enlil: EnlilEstimate | None = None

    if selected is not None:
        # DONKI CME speed is reported in km/s; the stage contract is m/s.
        speed_kms = _parse_float(selected.get("speed"), "speed", ctx, non_negative=True)
        if speed_kms is not None:
            speed_m_s = speed_kms * 1000.0
        elif "speed" in ctx.missing_fields:
            ctx.flag("missing_cme_speed")

        half_angle_deg = _parse_float(
            selected.get("halfAngle"), "halfAngle", ctx, non_negative=True
        )
        latitude_deg = _parse_float(selected.get("latitude"), "latitude", ctx)
        longitude_deg = _parse_float(selected.get("longitude"), "longitude", ctx)
        analysis_time = _parse_datetime(
            selected.get("time21_5"), "time21_5", ctx, record_missing=False
        )
        enlil = _parse_enlil_list(selected.get("enlilList"), ctx)
    else:
        for field_name in ("speed", "halfAngle", "latitude", "longitude"):
            ctx.missing(field_name)
        ctx.flag("missing_cme_speed")
        ctx.flag("missing_enlil_list")

    return ParsedCmeRecord(
        activity_id=activity_id,
        start_time=start_time,
        source_location=source_location,
        active_region_num=active_region_num,
        speed_m_s=speed_m_s,
        half_angle_deg=half_angle_deg,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        analysis_time=analysis_time,
        linked_events=linked_events,
        analysis_index=analysis_index,
        analysis_count=analysis_count,
        is_most_accurate=selected_is_most_accurate,
        analysis_selection_fallback=selection_fallback,
        enlil=enlil,
        enlil_available=enlil is not None,
        missing_fields=ctx.missing_fields,
        warnings=ctx.warnings,
        fallback_flags=ctx.fallback_flags,
    )


def load_cme_record(
    path: str | Path,
    *,
    activity_id: str | None = None,
) -> ParsedCmeRecord:
    """Load and parse a DONKI CME JSON file (single object or response list)."""

    source = Path(path)
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise EnlilParseError(f"Cannot read DONKI CME JSON at {source}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise EnlilParseError(f"Invalid DONKI CME JSON at {source}: {exc}") from exc

    if isinstance(raw, list):
        if activity_id is not None:
            matches = [
                item
                for item in raw
                if isinstance(item, Mapping)
                and (
                    _parse_optional_text(item.get("activityID", item.get("activityId")))
                    == activity_id
                )
            ]
            if not matches:
                raise EnlilParseError(
                    f"No DONKI CME record with activityID={activity_id!r} in {source}"
                )
            raw = matches[0]
        elif len(raw) == 1:
            raw = raw[0]
        else:
            raise EnlilParseError(
                f"DONKI CME file {source} contains {len(raw)} records; "
                "pass activity_id to select one"
            )

    return parse_cme_record(raw)


# Convenience aliases matching common call sites.
parse_donki_cme = parse_cme_record
load_donki_cme = load_cme_record


class EvoL1Series(SophonModel):
    """Time series extracted from an archived WSA-ENLIL ``evo.l1.nc`` file."""

    source_path: str
    times: list[UtcDatetime]
    speed_m_s: list[float]
    density_cm3: list[float] | None = None


def _netcdf_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        # numpy datetime64 strings can carry nanoseconds; normalize to microseconds.
        nanosecond_match = re.match(r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2})(?:\.(\d+))?$", text)
        if nanosecond_match:
            base, fraction = nanosecond_match.groups()
            text = base + (f".{fraction[:6]}" if fraction else "")
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _da_to_list(data_array: Any) -> list[Any]:
    import numpy as np  # numpy is a core Sophon dependency

    values = np.asarray(data_array.values)
    if values.ndim > 1:
        if values.size == 0:
            return []
        # evo.l1.nc should be a point time series; tolerate singleton extra axes.
        singleton_axes = tuple(axis for axis, size in enumerate(values.shape) if size == 1)
        values = np.squeeze(values, axis=singleton_axes) if singleton_axes else values
        if values.ndim > 1:
            raise EnlilArchiveError(
                "evo.l1.nc time-series variable is not one-dimensional after squeezing"
            )
    return values.tolist()


def load_evo_l1_netcdf(path: str | Path) -> EvoL1Series:
    """Optionally read speed/density/time from an archived ENLIL ``evo.l1.nc``.

    Requires the optional ``xarray`` package (with a netCDF backend such as
    netCDF4/h5netcdf) at call time; it is intentionally not a Stage 2 test
    dependency. Speeds are normalized to m/s, matching the DONKI parser contract.
    """

    source = Path(path)
    if not source.is_file():
        raise EnlilArchiveError(f"ENLIL evo.l1 netCDF file not found: {source}")
    try:
        import xarray as xr
    except ImportError as exc:
        raise EvoL1UnavailableError(
            "Reading archived ENLIL evo.l1.nc requires the optional 'xarray' "
            "and a netCDF backend package (for example netCDF4)."
        ) from exc

    try:
        dataset = xr.open_dataset(source)
    except Exception as exc:  # pragma: no cover - depends on optional backend
        raise EnlilArchiveError(f"Cannot open ENLIL evo.l1 netCDF {source}: {exc}") from exc

    with dataset:
        time_name = next(
            (name for name in ("time", "times", "t") if name in dataset.variables),
            None,
        )
        speed_name = next(
            (name for name in ("v", "vr", "v_r", "speed", "u", "ur") if name in dataset.variables),
            None,
        )
        if time_name is None or speed_name is None:
            raise EnlilArchiveError(
                f"ENLIL evo.l1 netCDF {source} needs time and radial speed variables "
                f"(found {sorted(dataset.variables)})"
            )

        times = [_netcdf_datetime(value) for value in _da_to_list(dataset[time_name])]
        raw_speed = _da_to_list(dataset[speed_name])
        speed_units = str(dataset[speed_name].attrs.get("units", "")).lower()
        speed_scale = 1.0 if ("m/s" in speed_units or "m s-1" in speed_units) else 1000.0
        speeds = [float(value) * speed_scale for value in raw_speed]

        density_name = next(
            (name for name in ("n", "np", "n_p", "density", "rho") if name in dataset.variables),
            None,
        )
        density: list[float] | None = None
        if density_name is not None:
            raw_density = _da_to_list(dataset[density_name])
            density = [float(value) for value in raw_density]

    if len(times) != len(speeds):
        raise EnlilArchiveError(
            f"ENLIL evo.l1 netCDF {source} has mismatched time/speed lengths "
            f"({len(times)} vs {len(speeds)})"
        )
    if density is not None and len(density) != len(times):
        raise EnlilArchiveError(
            f"ENLIL evo.l1 netCDF {source} has mismatched density length "
            f"({len(density)} vs {len(times)})"
        )
    return EvoL1Series(
        source_path=str(source),
        times=times,
        speed_m_s=speeds,
        density_cm3=density,
    )


read_evo_l1_netcdf = load_evo_l1_netcdf


__all__ = [
    "DONKI_CME_URL",
    "EnlilArchiveError",
    "EnlilEstimate",
    "EnlilImpact",
    "EnlilParseError",
    "EvoL1Series",
    "EvoL1UnavailableError",
    "ParsedCmeRecord",
    "load_cme_record",
    "load_donki_cme",
    "load_evo_l1_netcdf",
    "parse_cme_record",
    "parse_donki_cme",
    "read_evo_l1_netcdf",
]
