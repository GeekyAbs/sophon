import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from sophon.schemas import (
    ActiveRegion,
    EvidenceRecord,
    SeriesBand,
    SolarFlareForecast,
    SolarStageOutput,
)
from sophon.solar.loader import (
    DEFAULT_RUN_ID,
    PrecomputedSolarProvider,
    SolarBundleNotFoundError,
    SolarBundleValidationError,
    SolarLoaderError,
    SolarProvider,
    run_solar_stage,
)
from sophon.solar.precompute import BUNDLE_FILES, run_precompute

EVENT_ID = "2024-05-10"
SCENARIO_TIME = datetime(2024, 5, 10, 0, 0, tzinfo=UTC)
BUNDLE_DIR = Path(__file__).resolve().parents[1] / "data" / "surya_precomputed" / EVENT_ID


def _copy_committed_bundle(tmp_path: Path) -> Path:
    target = tmp_path / EVENT_ID
    target.mkdir()
    for name in BUNDLE_FILES:
        shutil.copy2(BUNDLE_DIR / name, target / name)
    return target


def test_run_solar_stage_loads_committed_bundle():
    output, evidence = run_solar_stage(EVENT_ID, SCENARIO_TIME, run_id="run-7")

    assert isinstance(output, SolarStageOutput)
    assert output.event_id == EVENT_ID
    assert output.model == "Surya 1.0"
    assert output.model_version == "surya.366m.v1.0"
    assert output.generation_mode == "precomputed"
    assert output.out_of_sample is True
    assert output.generated_at == SCENARIO_TIME

    assert len(output.flare_forecast.times) == 24
    assert len(output.active_regions) == 12
    assert len(output.solar_wind_l1.times) == 96
    for times in (output.flare_forecast.times, output.solar_wind_l1.times):
        assert times == sorted(times)
        assert len(times) == len(set(times))

    assert all(0.0 <= p <= 1.0 for p in output.flare_forecast.m_class_prob)
    assert all(0.0 <= p <= 1.0 for p in output.flare_forecast.x_class_prob)
    assert all(0.0 <= region.m_prob <= 1.0 for region in output.active_regions)
    assert all(0.0 <= region.x_prob <= 1.0 for region in output.active_regions)

    assert any("out-of-sample" in caveat.lower() for caveat in output.caveats)
    assert any("fallback_proxy" in caveat for caveat in output.caveats)

    assert evidence
    assert [record.id for record in evidence] == [
        "EV-SOL-01",
        "EV-SOL-02",
        "EV-SOL-03",
        "EV-SOL-04",
    ]


def test_evidence_summarizes_committed_artifact_values():
    _, evidence = run_solar_stage(EVENT_ID, SCENARIO_TIME, run_id="run-7")

    raw_flare = json.loads((BUNDLE_DIR / "flare_forecast.json").read_text())
    raw_regions = json.loads((BUNDLE_DIR / "active_regions.json").read_text())
    raw_wind = json.loads((BUNDLE_DIR / "solar_wind_l1.json").read_text())

    by_metric = {record.metric: record for record in evidence}

    m_class = by_metric["solar_flare_m_class_peak_probability"]
    assert m_class.value == pytest.approx(max(raw_flare["mClassProb"]))
    assert m_class.unit == "probability"

    x_class = by_metric["solar_flare_x_class_peak_probability"]
    assert x_class.value == pytest.approx(max(raw_flare["xClassProb"]))
    assert x_class.unit == "probability"

    size_check = by_metric["solar_active_region_count"]
    largest = max(raw_regions, key=lambda region: region["sizeUhem"])
    assert size_check.value == len(raw_regions)
    assert largest["id"] in size_check.claim
    assert size_check.unit == "count"

    wind = by_metric["solar_wind_v_l1_peak_kms"]
    assert wind.value == pytest.approx(max(raw_wind["median"]))
    assert wind.unit == "km/s"

    for record in evidence:
        assert isinstance(record, EvidenceRecord)
        assert record.run_id == "run-7"
        assert record.stage == "solar"
        assert record.model == "Surya 1.0"
        assert record.model_version == "surya.366m.v1.0"
        assert record.source
        assert record.uncertainty
        assert record.output
        assert record.timestamp == SCENARIO_TIME


def test_missing_event_bundle_names_expected_path():
    expected = Path(__file__).resolve().parents[1] / "data" / "surya_precomputed" / "1999-01-01"

    with pytest.raises(SolarBundleNotFoundError) as excinfo:
        run_solar_stage("1999-01-01", SCENARIO_TIME)

    message = str(excinfo.value)
    assert str(expected) in message
    assert "1999-01-01" in message


def test_missing_bundle_file_raises_not_found_with_path(tmp_path):
    run_precompute(event_id=EVENT_ID, output_dir=tmp_path / EVENT_ID, dry_run=True)
    missing_path = tmp_path / EVENT_ID / "manifest.json"
    missing_path.unlink()

    provider = PrecomputedSolarProvider(bundle_root=tmp_path)
    with pytest.raises(SolarBundleNotFoundError) as excinfo:
        run_solar_stage(EVENT_ID, SCENARIO_TIME, provider=provider)

    assert str(missing_path) in str(excinfo.value)


def test_malformed_probability_raises_validation_error_naming_file(tmp_path):
    target = _copy_committed_bundle(tmp_path)
    flare_path = target / "flare_forecast.json"
    flare = json.loads(flare_path.read_text())
    flare["mClassProb"][0] = 1.4
    flare_path.write_text(json.dumps(flare, indent=2))

    provider = PrecomputedSolarProvider(bundle_root=tmp_path)
    with pytest.raises(SolarBundleValidationError) as excinfo:
        run_solar_stage(EVENT_ID, SCENARIO_TIME, provider=provider)

    assert "flare_forecast.json" in str(excinfo.value)


def test_non_monotonic_wind_times_raise_validation_error(tmp_path):
    target = _copy_committed_bundle(tmp_path)
    wind_path = target / "solar_wind_l1.json"
    wind = json.loads(wind_path.read_text())
    wind["times"][1] = wind["times"][0]
    wind_path.write_text(json.dumps(wind, indent=2))

    provider = PrecomputedSolarProvider(bundle_root=tmp_path)
    with pytest.raises(SolarBundleValidationError) as excinfo:
        run_solar_stage(EVENT_ID, SCENARIO_TIME, provider=provider)

    assert "solar_wind_l1.json" in str(excinfo.value)


def test_empty_forecast_series_raises_validation_error(tmp_path):
    target = _copy_committed_bundle(tmp_path)
    flare_path = target / "flare_forecast.json"
    flare = json.loads(flare_path.read_text())
    flare["times"] = []
    flare["mClassProb"] = []
    flare["xClassProb"] = []
    flare_path.write_text(json.dumps(flare, indent=2))

    provider = PrecomputedSolarProvider(bundle_root=tmp_path)
    with pytest.raises(SolarBundleValidationError, match="empty forecast series"):
        run_solar_stage(EVENT_ID, SCENARIO_TIME, provider=provider)


def test_bundle_event_id_mismatch_raises_validation_error(tmp_path):
    target = _copy_committed_bundle(tmp_path)
    manifest_path = target / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["eventId"] = "2024-05-11"
    manifest_path.write_text(json.dumps(manifest, indent=2))

    provider = PrecomputedSolarProvider(bundle_root=tmp_path)
    with pytest.raises(SolarBundleValidationError, match="declares event_id"):
        run_solar_stage(EVENT_ID, SCENARIO_TIME, provider=provider)


def test_naive_scenario_time_is_rejected():
    with pytest.raises(SolarLoaderError, match="timezone-aware"):
        run_solar_stage(EVENT_ID, datetime(2024, 5, 10, 0, 0))


def test_mock_bundle_propagates_generation_mode_and_caveats(tmp_path):
    run_precompute(event_id=EVENT_ID, output_dir=tmp_path / EVENT_ID, dry_run=True)
    provider = PrecomputedSolarProvider(bundle_root=tmp_path)

    output, evidence = run_solar_stage(EVENT_ID, SCENARIO_TIME, provider=provider)

    assert output.generation_mode == "mock"
    assert any("mock" in caveat.lower() or "dry-run" in caveat.lower() for caveat in output.caveats)
    assert any(
        "mock" in record.uncertainty.lower() or "dry-run" in record.uncertainty.lower()
        for record in evidence
    )


class _StubSolarProvider:
    def __init__(
        self,
        result: tuple[SolarStageOutput, list[EvidenceRecord]],
    ) -> None:
        self.result = result
        self.calls: list[tuple[str, datetime, str]] = []

    def run(
        self,
        event_id: str,
        scenario_time: datetime,
        *,
        run_id: str = DEFAULT_RUN_ID,
    ) -> tuple[SolarStageOutput, list[EvidenceRecord]]:
        self.calls.append((event_id, scenario_time, run_id))
        return self.result


def test_stub_provider_satisfies_protocol_and_is_used():
    t0 = int(SCENARIO_TIME.timestamp())
    stub_output = SolarStageOutput(
        event_id="stub-event",
        generated_at=SCENARIO_TIME,
        model="Stub Surya",
        model_version="stub-1",
        generation_mode="live_inference",
        out_of_sample=None,
        flare_forecast=SolarFlareForecast(
            times=[t0],
            m_class_prob=[0.1],
            x_class_prob=[0.01],
        ),
        active_regions=[
            ActiveRegion(
                id="AR-1",
                size_uhem=100.0,
                mag_class="beta",
                m_prob=0.1,
                x_prob=0.01,
                disk_x_pct=50.0,
                disk_y_pct=50.0,
            )
        ],
        solar_wind_l1=SeriesBand(
            times=[t0],
            median=[400.0],
            p10=[350.0],
            p90=[450.0],
        ),
        caveats=[],
    )
    stub_evidence = [
        EvidenceRecord(
            id="EV-STUB-01",
            run_id="stub-run",
            stage="solar",
            claim="Stub output.",
            metric="stub_metric",
            value=1.0,
            unit="probability",
            source="stub",
            model="Stub Surya",
            model_version="stub-1",
            output="stub output",
            timestamp=SCENARIO_TIME,
            uncertainty="stub uncertainty",
        )
    ]
    stub = _StubSolarProvider((stub_output, stub_evidence))

    assert isinstance(stub, SolarProvider)
    got_output, got_evidence = run_solar_stage(
        "stub-event",
        SCENARIO_TIME,
        run_id="stub-run",
        provider=stub,
    )

    assert got_output is stub_output
    assert got_evidence is stub_evidence
    assert stub.calls == [("stub-event", SCENARIO_TIME, "stub-run")]
