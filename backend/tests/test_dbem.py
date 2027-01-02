from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from sophon.propagation import (
    ANALYTIC_METHOD,
    ANALYTIC_MODEL,
    ANALYTIC_MODEL_VERSION,
    DEFAULT_ENSEMBLE_MEMBERS,
    DEFAULT_GAMMA,
    EXTERNAL_METHOD,
    EXTERNAL_MODEL,
    EXTERNAL_MODEL_VERSION,
    DbemInputError,
    DbemParseError,
    DbemUnavailableError,
    find_dbem_root,
    parse_dbem_model_input,
    parse_dbem_results,
    parse_ensemble_runs,
    parse_results_txt,
    run_analytic_dbem,
    run_dbem,
    run_external_dbem,
    write_dbem_inputs,
)

BENCHMARK_START = datetime(2024, 5, 8, 5, 36, tzinfo=UTC)
BENCHMARK_ENLIL_ARRIVAL = datetime(2024, 5, 10, 12, 14, tzinfo=UTC)


def _zero_spread_kwargs():
    return {
        "speed_sigma_m_s": 0.0,
        "half_width_sigma_deg": 0.0,
        "solar_wind_speed_sigma_m_s": 0.0,
        "gamma_sigma": 0.0,
        "ensemble_members": 8,
        "seed": 7,
    }


def test_analytic_fallback_benchmark_arrival_window_and_metadata():
    """Benchmark 2024-05-08 CME (870 km/s, 43 deg half-width, W09).

    With DBEM's sample model defaults (gamma=0.1, wc=350 km/s), the drag-based
    ensemble should arrive around 2024-05-10, within hours of the DONKI ENLIL
    shock estimate 2024-05-10T12:14Z. It is a drag-only ensemble estimate, not a
    precise MHD prediction, so the test asserts a generous +/-8 h median window
    and ordered p10/median/p90 percentiles.
    """

    result = run_analytic_dbem(
        BENCHMARK_START,
        870_000.0,
        43.0,
        350_000.0,
        0.1,
        cme_longitude_deg=9.0,
        seed=DEFAULT_ENSEMBLE_MEMBERS,
    )

    assert result.method == ANALYTIC_METHOD
    assert result.model == ANALYTIC_MODEL
    assert result.model_version == ANALYTIC_MODEL_VERSION
    assert result.is_fallback is True
    assert result.target == "Earth"
    assert result.cme_start_time == BENCHMARK_START
    assert result.ensemble_members == DEFAULT_ENSEMBLE_MEMBERS
    assert 0.0 <= result.arrival_probability <= 1.0
    assert result.arrival_probability == 1.0
    assert result.arrival_speed > 0.0
    assert result.arrival_speed == result.arrival_speed_m_s
    assert result.arrival_speed_kms == pytest.approx(result.arrival_speed / 1000.0)
    assert 300_000.0 < result.arrival_speed < 900_000.0
    assert "analytic" in result.caveats[0].lower()
    assert "not a full mhd simulation" in result.caveats[0].lower()

    for value in (result.arrival_p10, result.arrival_median, result.arrival_p90):
        assert value.tzinfo is UTC
    assert BENCHMARK_START < result.arrival_p10
    assert result.arrival_p10 < result.arrival_median < result.arrival_p90
    assert abs((result.arrival_median - BENCHMARK_ENLIL_ARRIVAL).total_seconds()) < 8 * 3600
    assert result.arrival_start_epoch < result.arrival_end_epoch


def test_analytic_fallback_is_deterministic_for_same_seed():
    kwargs = {
        "cme_start_time": BENCHMARK_START,
        "cme_speed_m_s": 870_000.0,
        "half_width_deg": 43.0,
        "solar_wind_speed_m_s": 350_000.0,
        "gamma": 0.1,
        "cme_longitude_deg": 9.0,
        "ensemble_members": 200,
        "seed": 1234,
    }
    first = run_analytic_dbem(**kwargs)
    second = run_analytic_dbem(**kwargs)
    different_seed = run_analytic_dbem(**{**kwargs, "seed": 5678})

    assert first.model_dump() == second.model_dump()
    assert first.arrival_p10 == second.arrival_p10
    assert first.arrival_median == second.arrival_median
    assert first.arrival_p90 == second.arrival_p90
    assert first.arrival_speed == second.arrival_speed
    assert different_seed.arrival_median != first.arrival_median


def test_analytic_fallback_moves_in_physically_expected_directions():
    zero = _zero_spread_kwargs()
    baseline = run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, 350_000.0, 0.1, **zero)
    faster = run_analytic_dbem(BENCHMARK_START, 1_200_000.0, 43.0, 350_000.0, 0.1, **zero)
    slower = run_analytic_dbem(BENCHMARK_START, 600_000.0, 43.0, 350_000.0, 0.1, **zero)
    stronger_wind = run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, 500_000.0, 0.1, **zero)
    weaker_wind = run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, 250_000.0, 0.1, **zero)
    stronger_drag = run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, 350_000.0, 0.2, **zero)
    weaker_drag = run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, 350_000.0, 0.05, **zero)

    # Zero spread => every member is identical, so percentiles collapse.
    assert baseline.arrival_p10 == baseline.arrival_median == baseline.arrival_p90
    assert faster.arrival_median < baseline.arrival_median < slower.arrival_median
    assert faster.arrival_speed > baseline.arrival_speed > slower.arrival_speed

    # Faster background wind reduces drag braking for this fast CME.
    assert stronger_wind.arrival_median < baseline.arrival_median < weaker_wind.arrival_median
    # Stronger drag parameter slows a super-solar-wind CME more.
    assert stronger_drag.arrival_median > baseline.arrival_median > weaker_drag.arrival_median
    assert stronger_drag.arrival_speed < baseline.arrival_speed < weaker_drag.arrival_speed


def test_analytic_fallback_cone_geometry_and_probability():
    on_axis = run_analytic_dbem(
        BENCHMARK_START,
        870_000.0,
        43.0,
        cme_longitude_deg=0.0,
        ensemble_members=100,
        seed=42,
    )
    assert on_axis.arrival_probability == 1.0

    partial = run_analytic_dbem(
        BENCHMARK_START,
        870_000.0,
        43.0,
        cme_longitude_deg=42.0,
        half_width_sigma_deg=5.0,
        ensemble_members=200,
        seed=42,
    )
    assert 0.0 < partial.arrival_probability < 1.0
    assert partial.arrival_p10 <= partial.arrival_median <= partial.arrival_p90

    miss = run_analytic_dbem(
        BENCHMARK_START,
        870_000.0,
        20.0,
        cme_longitude_deg=120.0,
        ensemble_members=50,
        seed=42,
    )
    assert miss.arrival_probability == 0.0
    assert miss.arrival_p10 <= miss.arrival_median <= miss.arrival_p90
    assert any("no ensemble member" in caveat.lower() for caveat in miss.caveats)


def test_analytic_fallback_rejects_invalid_inputs():
    with pytest.raises(DbemInputError, match="timezone-aware"):
        run_analytic_dbem(datetime(2024, 5, 8, 5, 36), 870_000.0, 43.0)
    with pytest.raises(DbemInputError, match="cme_speed_m_s"):
        run_analytic_dbem(BENCHMARK_START, 0.0, 43.0)
    with pytest.raises(DbemInputError, match="half_width_deg"):
        run_analytic_dbem(BENCHMARK_START, 870_000.0, 90.0)
    with pytest.raises(DbemInputError, match="gamma"):
        run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, gamma=-0.1)
    with pytest.raises(DbemInputError, match="ensemble_members"):
        run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, ensemble_members=0)
    with pytest.raises(DbemInputError, match="Unsupported DBEM target"):
        run_analytic_dbem(BENCHMARK_START, 870_000.0, 43.0, target="Pluto")


def test_write_dbem_inputs_matches_upstream_file_contract(tmp_path):
    input_dir = tmp_path / "INPUT"
    csv_path, model_path = write_dbem_inputs(
        input_dir,
        cme_start_time=BENCHMARK_START,
        cme_speed_m_s=870_000.0,
        half_width_deg=43.0,
        solar_wind_speed_m_s=350_000.0,
        gamma=0.1,
        gamma_sigma=0.05,
        solar_wind_speed_sigma_m_s=50_000.0,
        r0_solar_radii=21.5,
        target="Earth",
        cme_longitude_deg=9.0,
        cme_latitude_deg=-7.0,
    )

    assert csv_path == input_dir / "CME_input.csv"
    assert model_path == input_dir / "model_input.txt"
    csv_lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert csv_lines[0] == "ID,,lat,phi_CME,omega,v0"
    row = csv_lines[1].split(",")
    assert row[0] == "1"
    assert row[1] == "2024-05-08 05:36:00"
    assert float(row[2]) == pytest.approx(-7.0)
    assert float(row[3]) == pytest.approx(9.0)
    assert float(row[4]) == pytest.approx(43.0)
    # Upstream DBEM input is km/s while Sophon input was m/s.
    assert float(row[5]) == pytest.approx(870.0)

    model_text = model_path.read_text(encoding="utf-8")
    assert "gamma = 0.1" in model_text
    parsed = parse_dbem_model_input(model_path)
    assert parsed["gamma"] == pytest.approx(DEFAULT_GAMMA)
    assert parsed["gamma_err"] == pytest.approx(0.05)
    assert parsed["wc"] == pytest.approx(350.0)
    assert parsed["wc_err"] == pytest.approx(50.0)
    assert parsed["R0"] == pytest.approx(21.5)
    assert parsed["htarget"] == 3

    for target, expected_code in (
        ("Mercury", 1),
        ("Venus", 2),
        ("Earth", 3),
        ("Mars", 4),
        ("STEREO-A", 5),
        ("STEREO A", 5),
        ("STA", 5),
        ("STEREO-B", 6),
    ):
        target_dir = tmp_path / f"target-{expected_code}-{target.replace(' ', '_')}"
        _, target_model = write_dbem_inputs(
            target_dir,
            cme_start_time=BENCHMARK_START,
            cme_speed_m_s=870_000.0,
            half_width_deg=43.0,
            target=target,
        )
        assert parse_dbem_model_input(target_model)["htarget"] == expected_code

    with pytest.raises(DbemInputError, match="Unsupported DBEM target"):
        write_dbem_inputs(
            tmp_path / "bad-target",
            cme_start_time=BENCHMARK_START,
            cme_speed_m_s=870_000.0,
            half_width_deg=43.0,
            target="Pluto",
        )


def _write_sample_outputs(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "results.txt").write_text(
        "ci_down median ci_up\n"
        "2024-05-10 06:00:00 2024-05-10 12:00:00 2024-05-10 18:00:00\n"
        "50.0 60.0 70.0\n"
        "500.0 600.0 700.0\n",
        encoding="utf-8",
    )
    # Upstream structured numpy output: TT_h arrival_dt v_tar a_tar dist_R
    # hit_target CME_dt v0 gamma wc omega phi_CME.
    rows = [
        "72.00 2024-05-10T06:00:00 500 -0.3 216.8 1 2024-05-08T05:36:00 870 0.05 300 58 -49",
        "78.00 2024-05-10T12:00:00 600 -0.3 216.8 1 2024-05-08T05:36:00 870 0.10 350 58 -49",
        "84.00 2024-05-10T18:00:00 700 -0.3 216.8 1 2024-05-08T05:36:00 870 0.15 400 58 -49",
        "66.00 2024-05-10T00:00:00 800 -0.3 216.8 0 2024-05-08T05:36:00 870 0.05 300 58 -49",
    ]
    (directory / "ensemble_runs.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_parse_dbem_outputs_maps_files_to_result_contract(tmp_path):
    output_dir = tmp_path / "OUTPUT"
    _write_sample_outputs(output_dir)

    runs = parse_ensemble_runs(output_dir / "ensemble_runs.txt")
    assert len(runs) == 4
    assert [run.hit_target for run in runs] == [True, True, True, False]
    assert runs[0].arrival_time == datetime(2024, 5, 10, 6, 0, tzinfo=UTC)

    summary = parse_results_txt(output_dir / "results.txt")
    assert summary.median == datetime(2024, 5, 10, 12, 0, tzinfo=UTC)
    assert summary.arrival_speed_kms_median == pytest.approx(600.0)

    result = parse_dbem_results(output_dir, target="Earth")

    assert result.method == EXTERNAL_METHOD
    assert result.model == EXTERNAL_MODEL
    assert result.model_version == EXTERNAL_MODEL_VERSION
    assert result.is_fallback is False
    assert result.target == "Earth"
    assert result.ensemble_members == 4
    assert result.arrival_probability == pytest.approx(0.75)
    assert result.arrival_median == datetime(2024, 5, 10, 12, 0, tzinfo=UTC)
    assert result.arrival_p10 < result.arrival_median < result.arrival_p90
    assert result.arrival_speed == pytest.approx(600_000.0)
    assert result.arrival_speed_kms == pytest.approx(600.0)
    assert result.arrival_speed_p10 == pytest.approx(520_000.0)
    assert result.arrival_speed_p90 == pytest.approx(680_000.0)
    assert result.cme_start_time == datetime(2024, 5, 8, 5, 36, tzinfo=UTC)


def test_parse_dbem_results_with_results_txt_only(tmp_path):
    output_dir = tmp_path / "OUTPUT"
    output_dir.mkdir()
    (output_dir / "results.txt").write_text(
        "ci_down median ci_up\n"
        "2024-05-10 06:00:00 2024-05-10 12:00:00 2024-05-10 18:00:00\n"
        "50.0 60.0 70.0\n"
        "500.0 600.0 700.0\n",
        encoding="utf-8",
    )

    result = parse_dbem_results(
        tmp_path,
        target="Mars",
        arrival_probability=0.75,
        ensemble_members=4,
    )

    assert result.method == EXTERNAL_METHOD
    assert result.target == "Mars"
    assert result.arrival_p10 == datetime(2024, 5, 10, 6, 0, tzinfo=UTC)
    assert result.arrival_median == datetime(2024, 5, 10, 12, 0, tzinfo=UTC)
    assert result.arrival_p90 == datetime(2024, 5, 10, 18, 0, tzinfo=UTC)
    assert result.arrival_probability == pytest.approx(0.75)
    assert result.ensemble_members == 4
    assert result.arrival_speed == pytest.approx(600_000.0)
    assert any("results.txt only" in caveat for caveat in result.caveats)


def test_parse_upstream_buggy_ci_up_timestamp_is_clamped_with_caveat(tmp_path):
    # Upstream DBEM-0.46b writes ci_up arrival timestamp equal to ci_down.
    results_path = tmp_path / "results.txt"
    results_path.write_text(
        "ci_down median ci_up\n"
        "2024-05-10 06:00:00 2024-05-10 12:00:00 2024-05-10 06:00:00\n"
        "50.0 60.0 70.0\n"
        "500.0 600.0 700.0\n",
        encoding="utf-8",
    )

    result = parse_dbem_results(tmp_path)

    assert result.arrival_p10 <= result.arrival_median <= result.arrival_p90
    assert result.arrival_p90 == result.arrival_median
    assert any("bug" in caveat.lower() for caveat in result.caveats)


def test_dbem_parsers_raise_clear_errors_for_bad_files(tmp_path):
    with pytest.raises(DbemParseError, match="12 ensemble_runs columns"):
        bad_runs = tmp_path / "ensemble_runs.txt"
        bad_runs.write_text("not enough columns\n", encoding="utf-8")
        parse_ensemble_runs(bad_runs)

    with pytest.raises(DbemParseError, match="arrival timestamps"):
        bad_results = tmp_path / "results.txt"
        bad_results.write_text("ci_down median ci_up\nbad\n1 2 3\n4 5 6\n")
        parse_results_txt(bad_results)

    with pytest.raises(DbemParseError, match="missing DBEM model inputs"):
        bad_model = tmp_path / "model_input.txt"
        bad_model.write_text("gamma = 0.1\n", encoding="utf-8")
        parse_dbem_model_input(bad_model)

    with pytest.raises(DbemParseError, match="No DBEM results"):
        parse_dbem_results(tmp_path / "missing-output")


def test_run_dbem_uses_analytic_fallback_without_external_checkout(tmp_path):
    result = run_dbem(
        BENCHMARK_START,
        870_000.0,
        43.0,
        cme_longitude_deg=9.0,
        dbem_root=tmp_path / "not-a-dbem-checkout",
        ensemble_members=100,
        seed=11,
    )

    assert result.method == ANALYTIC_METHOD
    assert result.is_fallback is True
    assert result.ensemble_members == 100

    explicit = run_dbem(
        BENCHMARK_START,
        870_000.0,
        43.0,
        cme_longitude_deg=9.0,
        force_analytic=True,
        ensemble_members=100,
        seed=11,
    )
    assert explicit.model_dump() == result.model_dump()

    with pytest.raises(DbemUnavailableError, match="not found"):
        run_external_dbem(
            tmp_path / "missing-dbem",
            cme_start_time=BENCHMARK_START,
            cme_speed_m_s=870_000.0,
            half_width_deg=43.0,
        )


def test_default_analytic_path_does_not_call_subprocess(monkeypatch):
    def fail_subprocess(*args, **kwargs):
        raise AssertionError("fallback path must not execute a subprocess")

    monkeypatch.setattr("sophon.propagation.dbem.subprocess.run", fail_subprocess)
    monkeypatch.delenv("SOPHON_DBEM_ROOT", raising=False)
    monkeypatch.delenv("DBEM_ROOT", raising=False)

    result = run_dbem(
        BENCHMARK_START,
        870_000.0,
        43.0,
        force_analytic=True,
        ensemble_members=50,
        seed=3,
    )

    assert result.method == ANALYTIC_METHOD
    assert result.arrival_p10 <= result.arrival_median <= result.arrival_p90


DBEM_ROOT = find_dbem_root()


@pytest.mark.skipif(
    DBEM_ROOT is None,
    reason="External DBEM checkout not installed/configured",
)
def test_external_dbem_execution_when_configured():
    result = run_external_dbem(
        DBEM_ROOT,
        cme_start_time=BENCHMARK_START,
        cme_speed_m_s=870_000.0,
        half_width_deg=43.0,
        cme_longitude_deg=9.0,
        target="Earth",
        timeout_seconds=300.0,
    )

    assert result.method == EXTERNAL_METHOD
    assert result.ensemble_members >= 1
    assert result.arrival_p10 <= result.arrival_median <= result.arrival_p90
    assert (result.arrival_median - BENCHMARK_START) > timedelta(hours=12)
