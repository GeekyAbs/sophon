import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from sophon.solar.precompute import (
    BUNDLE_FILES,
    BundleOverwriteError,
    PrecomputeError,
    main,
    run_precompute,
    validate_bundle,
)

EVENT_ID = "2024-05-10"
START = datetime(2024, 5, 10, 0, 0, tzinfo=UTC)


def read_json(path: Path):
    return json.loads(path.read_text())


def test_dry_run_writes_complete_marked_bundle(tmp_path):
    manifest = run_precompute(
        event_id=EVENT_ID,
        output_dir=tmp_path,
        dry_run=True,
        generated_at=datetime(2024, 5, 10, 12, 0, tzinfo=UTC),
    )

    for filename in BUNDLE_FILES:
        assert (tmp_path / filename).is_file(), f"missing {filename}"

    assert manifest.event_id == EVENT_ID
    assert manifest.model == "Surya 1.0"
    assert manifest.model_version == "surya.366m.v1.0"
    assert manifest.generation_mode == "mock"
    assert manifest.out_of_sample is True
    assert manifest.generated_at == datetime(2024, 5, 10, 12, 0, tzinfo=UTC)
    assert manifest.input_timestamps == [
        datetime(2024, 5, 9, 23, 0, tzinfo=UTC),
        datetime(2024, 5, 10, 0, 0, tzinfo=UTC),
    ]
    assert manifest.source_urls
    assert any(
        "mock" in caveat.lower() or "dry-run" in caveat.lower()
        for caveat in manifest.caveats
    )
    assert any("out-of-sample" in caveat.lower() for caveat in manifest.caveats)
    assert manifest.preview_file is None
    assert manifest.head_status

    raw_manifest = read_json(tmp_path / "manifest.json")
    assert raw_manifest["eventId"] == EVENT_ID
    assert raw_manifest["generationMode"] == "mock"
    assert raw_manifest["outOfSample"] is True


def test_dry_run_artifacts_are_valid_and_have_expected_shapes(tmp_path):
    run_precompute(event_id=EVENT_ID, output_dir=tmp_path, dry_run=True)

    flare = read_json(tmp_path / "flare_forecast.json")
    assert len(flare["times"]) == 24
    assert len(flare["mClassProb"]) == len(flare["xClassProb"]) == 24
    assert all(0.0 <= p <= 1.0 for p in flare["mClassProb"] + flare["xClassProb"])
    assert flare["uncertainty"]
    assert flare["times"][0] == int(START.timestamp())
    assert flare["times"][1] - flare["times"][0] == 3600

    regions = read_json(tmp_path / "active_regions.json")
    assert isinstance(regions, list) and regions
    for region in regions:
        assert {
            "id",
            "sizeUhem",
            "magClass",
            "mProb",
            "xProb",
            "diskXPct",
            "diskYPct",
        } <= region.keys()
        assert 0.0 <= region["mProb"] <= 1.0
        assert 0.0 <= region["xProb"] <= 1.0

    solar_wind = read_json(tmp_path / "solar_wind_l1.json")
    assert len(solar_wind["times"]) == 96
    assert len(solar_wind["median"]) == len(solar_wind["p10"]) == len(solar_wind["p90"]) == 96
    assert solar_wind["unit"] == "km/s"
    assert solar_wind["uncertainty"]
    for p10, median, p90 in zip(
        solar_wind["p10"], solar_wind["median"], solar_wind["p90"], strict=True
    ):
        assert 0.0 < p10 <= median <= p90

    validated = validate_bundle(tmp_path)
    assert validated.event_id == EVENT_ID


def test_dry_run_is_deterministic(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    fixed = datetime(2024, 5, 10, 12, 0, tzinfo=UTC)

    run_precompute(
        event_id=EVENT_ID, output_dir=first, dry_run=True, generated_at=fixed
    )
    run_precompute(
        event_id=EVENT_ID, output_dir=second, dry_run=True, generated_at=fixed
    )

    for filename in BUNDLE_FILES:
        assert (first / filename).read_text() == (second / filename).read_text()


def test_dry_run_refuses_to_overwrite_real_bundle_without_force(tmp_path):
    run_precompute(event_id=EVENT_ID, output_dir=tmp_path, dry_run=True)
    manifest_path = tmp_path / "manifest.json"
    real_manifest = read_json(manifest_path)
    real_manifest["generationMode"] = "precomputed"
    manifest_path.write_text(json.dumps(real_manifest, indent=2))

    with pytest.raises(BundleOverwriteError, match="forced"):
        run_precompute(event_id=EVENT_ID, output_dir=tmp_path, dry_run=True)

    repaired = run_precompute(event_id=EVENT_ID, output_dir=tmp_path, dry_run=True, force=True)
    assert repaired.generation_mode == "mock"
    assert read_json(manifest_path)["generationMode"] == "mock"


def test_validate_bundle_rejects_out_of_range_probability(tmp_path):
    run_precompute(event_id=EVENT_ID, output_dir=tmp_path, dry_run=True)
    flare_path = tmp_path / "flare_forecast.json"
    flare = read_json(flare_path)
    flare["mClassProb"][0] = 1.4
    flare_path.write_text(json.dumps(flare, indent=2))

    with pytest.raises(ValidationError):
        validate_bundle(tmp_path)


def test_validate_bundle_reports_missing_files(tmp_path):
    with pytest.raises(ValidationError):
        validate_bundle(tmp_path)


def test_cli_dry_run_writes_bundle(tmp_path, capsys):
    exit_code = main(
        [
            "--dry-run",
            "--event-id",
            EVENT_ID,
            "--output-dir",
            str(tmp_path),
        ]
    )

    assert exit_code == 0
    assert (tmp_path / "manifest.json").is_file()
    output = capsys.readouterr().out
    assert EVENT_ID in output
    assert "mock" in output.lower()


def test_real_mode_fails_with_actionable_gpu_guidance(tmp_path):
    with pytest.raises(PrecomputeError, match="dry-run|GPU"):
        run_precompute(event_id=EVENT_ID, output_dir=tmp_path, dry_run=False)
