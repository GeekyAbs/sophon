from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from sophon.schemas import (
    ActiveRegion,
    AlertItem,
    AssetExposureDetail,
    AssetFan,
    AssetRisk,
    AssetSpec,
    CmeEvent,
    DensityProfilePoint,
    EnvironmentalConditions,
    EvidenceRecord,
    FlareProbability,
    KpForecast,
    OrbitSpec,
    PredictedSpaceWeather,
    PropagationStageOutput,
    RecommendedAction,
    ReportPayload,
    RiskAssessmentResponse,
    RiskAssessRequest,
    RiskBreakdown,
    RiskStageOutput,
    SeriesBand,
    SolarFlareForecast,
    SolarStageOutput,
    UncertaintyFactor,
    UncertaintySummary,
    VLL1CrossCheck,
)

T0 = int(datetime(2024, 5, 10, 12, 0, tzinfo=UTC).timestamp())
T1 = int(datetime(2024, 5, 10, 13, 0, tzinfo=UTC).timestamp())
T2 = int(datetime(2024, 5, 10, 14, 0, tzinfo=UTC).timestamp())


def make_evidence(**overrides) -> EvidenceRecord:
    payload = {
        "id": "EV-01",
        "run_id": "run-2024-05-10",
        "stage": "risk",
        "claim": "Thermospheric density at 400 km rises about 3.2x during the storm main phase.",
        "metric": "rho_storm",
        "value": 3.2e-11,
        "unit": "kg/m^3",
        "source": "pymsis",
        "model": "pymsis (NRLMSISE-00)",
        "model_version": "nrlmsise00",
        "output": "rho_storm = 3.2e-11 kg/m^3 at 400 km",
        "timestamp": datetime(2024, 5, 10, 12, 14, tzinfo=UTC),
        "uncertainty": "factor 2",
    }
    payload.update(overrides)
    return EvidenceRecord(**payload)


def make_weather() -> PredictedSpaceWeather:
    band = SeriesBand(
        times=[T0, T1, T2],
        median=[450.0, 610.0, 760.0],
        p10=[410.0, 540.0, 670.0],
        p90=[500.0, 690.0, 850.0],
    )
    return PredictedSpaceWeather(
        flare_probability=FlareProbability(
            times=[T0, T1, T2],
            m_class=[12.0, 42.0, 20.0],
            x_class=[2.0, 11.0, 4.0],
        ),
        solar_wind=band,
        kp_forecast=KpForecast(times=[T0, T1, T2], kp=[2.0, 5.5, 7.0]),
        cme=CmeEvent(
            id="2024-05-08T05:36:00-CME-001",
            launched_at=int(datetime(2024, 5, 8, 5, 36, tzinfo=UTC).timestamp()),
            speed_kms=780.0,
            arrival_start=T0,
            arrival_end=T2,
            confidence=0.72,
        ),
    )


def make_response() -> RiskAssessmentResponse:
    evidence = make_evidence()
    fan = AssetFan(
        times=[T0, T1, T2],
        median=[40.0, 70.0, 88.0],
        p10=[34.0, 58.0, 76.0],
        p90=[46.0, 82.0, 96.0],
        past_times=[T0],
        past_median=[40.0],
    )
    asset = AssetRisk(
        asset_id="SAT-0421",
        score=88.0,
        state="critical",
        time_to_onset_h=18.0,
        breakdown=RiskBreakdown(drag=82.0, radiation=40.0, charging=35.0),
        fan=fan,
        summary="High drag. Orbit decay and charging exceed the envelope.",
    )
    exposure = AssetExposureDetail(
        asset_id="SAT-0421",
        altitude_km=300.0,
        density_quiet_kg_m3=4.2e-12,
        density_storm_kg_m3=1.34e-11,
        density_ratio=3.2,
        drag_acceleration_m_s2=4.8e-6,
        semi_major_axis_decay_m_per_day=120.0,
        altitude_loss_km=0.4,
        remaining_lifetime_years=1.8,
        uncertainty="factor 2",
        density_profile=[
            DensityProfilePoint(altitude_km=300.0, quiet_kg_m3=4.2e-12, storm_kg_m3=1.34e-11)
        ],
    )
    action = RecommendedAction(
        id="ACT-01",
        title="Raise perigee of POLARIS-4 before T+18h",
        detail="Peak drag arrives around T+21h.",
        eta="before T+18h",
        severity="critical",
        evidence_ids=["EV-01"],
    )
    alert = AlertItem(id="AL-1", at_h=18.0, state="warning", text="CME front reaches Earth.")
    uncertainty = UncertaintySummary(
        arrival_spread_hours=8.0,
        confidence=0.72,
        confidence_factors=[
            UncertaintyFactor(
                name="ENLIL vs DBEM spread",
                direction="reduces",
                detail="Arrival estimates differ by 4 hours.",
            )
        ],
        caveats=["Decision-support prototype; not an operational forecast."],
    )
    report = ReportPayload(
        markdown="# Sophon assessment\n\nStorm arrival expected around T+18h.",
        cited_evidence_ids=["EV-01"],
        mode="template",
        model=None,
        generated_at=datetime(2024, 5, 10, 12, 15, tzinfo=UTC),
    )
    return RiskAssessmentResponse(
        run_id="run-2024-05-10",
        generated_at=datetime(2024, 5, 10, 12, 15, tzinfo=UTC),
        scenario_time=T0,
        event_id="2024-05-10",
        data_mode="replay",
        environmental=EnvironmentalConditions(
            as_of=datetime(2024, 5, 10, 12, 0, tzinfo=UTC),
            solar_wind_speed_kms=780.0,
            proton_density_cm3=18.4,
            imf_bz_nt=-12.5,
            kp=7.0,
            f107=148.0,
            euv_index=3.2,
        ),
        weather=make_weather(),
        assets=[asset],
        asset_exposure=[exposure],
        actions=[action],
        evidence=[evidence],
        alerts=[alert],
        uncertainty=uncertainty,
        report=report,
    )


def test_response_serializes_dashboard_camel_case_keys():
    data = make_response().model_dump(mode="json", by_alias=True)

    for key in (
        "generatedAt",
        "scenarioTime",
        "environmental",
        "weather",
        "assets",
        "actions",
        "evidence",
        "alerts",
    ):
        assert key in data

    for key in ("runId", "eventId", "dataMode", "assetExposure", "uncertainty", "report"):
        assert key in data

    assert "run_id" not in data
    assert data["generatedAt"].startswith("2024-05-10T12:15:00")
    assert data["weather"]["flareProbability"]["mClass"] == [12.0, 42.0, 20.0]
    assert data["weather"]["solarWind"]["p10"] == [410.0, 540.0, 670.0]
    assert data["weather"]["kpForecast"]["kp"] == [2.0, 5.5, 7.0]
    assert data["weather"]["cme"]["arrivalStart"] == T0
    assert data["assets"][0]["assetId"] == "SAT-0421"
    assert data["assets"][0]["timeToOnsetH"] == 18.0
    assert data["assets"][0]["fan"]["pastTimes"] == [T0]
    assert data["actions"][0]["evidenceIds"] == ["EV-01"]
    assert data["alerts"][0]["atH"] == 18.0
    assert data["evidence"][0]["runId"] == "run-2024-05-10"
    assert data["evidence"][0]["modelVersion"] == "nrlmsise00"
    assert data["assetExposure"][0]["densityRatio"] == 3.2
    assert data["uncertainty"]["arrivalSpreadHours"] == 8.0
    assert data["uncertainty"]["confidenceFactors"][0]["direction"] == "reduces"
    assert data["report"]["citedEvidenceIds"] == ["EV-01"]


def test_response_round_trips_from_camel_case_json():
    data = make_response().model_dump(mode="json", by_alias=True)
    parsed = RiskAssessmentResponse.model_validate(data)
    assert parsed.model_dump(mode="json", by_alias=True) == data


def test_response_accepts_snake_case_python_field_names():
    data = make_response().model_dump(mode="json", by_alias=False)
    assert "run_id" in data
    assert "asset_exposure" in data
    assert "evidence_ids" in data["actions"][0]


def test_evidence_record_round_trips_every_provenance_field():
    for value in (3.2e-11, "factor 2", {"storm": 3.2e-11, "quiet": 1.0e-11}):
        record = make_evidence(value=value)
        serialized = record.model_dump(mode="json", by_alias=True)
        for field in (
            "id",
            "runId",
            "stage",
            "claim",
            "metric",
            "value",
            "unit",
            "source",
            "model",
            "modelVersion",
            "output",
            "timestamp",
            "uncertainty",
        ):
            assert field in serialized

        parsed = EvidenceRecord.model_validate_json(record.model_dump_json(by_alias=True))
        assert parsed == record

    serialized = make_evidence().model_dump(mode="json", by_alias=True)
    assert datetime.fromisoformat(serialized["timestamp"]).tzinfo is not None


def test_evidence_record_rejects_naive_timestamp():
    with pytest.raises(ValidationError):
        make_evidence(timestamp=datetime(2024, 5, 10, 12, 14))


def test_page_contracts_accept_camel_case_request_and_validate_horizon():
    request = RiskAssessRequest.model_validate(
        {
            "assetType": "satellite",
            "orbit": {"altitudeKm": 400.0, "inclinationDeg": 51.6},
        }
    )
    assert request.asset_type == "satellite"
    assert request.forecast_horizon_hours == 72
    assert request.orbit is not None
    assert request.orbit.altitude_km == 400.0

    with pytest.raises(ValidationError):
        RiskAssessRequest(forecast_horizon_hours=0)

    with pytest.raises(ValidationError):
        RiskAssessRequest(asset_type="submarine")

    with pytest.raises(ValidationError):
        OrbitSpec(altitude_km=-1.0, inclination_deg=51.6)


def test_asset_spec_accepts_dashboard_asset_fields():
    spec = AssetSpec(
        id="SAT-0421",
        name="POLARIS-4",
        operator="Northwind Space",
        orbit_class="LEO",
        altitude_km=300.0,
        inclination_deg=28.5,
        mass_kg=640.0,
        cross_section_m2=3.1,
        lat=12.0,
        lon=-38.0,
    )
    assert spec.model_dump(mode="json", by_alias=True)["orbitClass"] == "LEO"
    assert spec.drag_coefficient == 2.2


def test_series_band_rejects_mismatched_lengths():
    with pytest.raises(ValidationError):
        SeriesBand(times=[T0, T1], median=[1.0], p10=[1.0, 2.0], p90=[2.0, 3.0])


def test_stage_outputs_round_trip():
    weather = make_weather()
    response = make_response()

    solar = SolarStageOutput(
        event_id="2024-05-10",
        generated_at=datetime(2024, 5, 10, 12, 0, tzinfo=UTC),
        model_version="surya.366m.v1.0",
        generation_mode="precomputed",
        out_of_sample=True,
        flare_forecast=SolarFlareForecast(
            times=[T0, T1],
            m_class_prob=[0.12, 0.42],
            x_class_prob=[0.02, 0.11],
        ),
        active_regions=[
            ActiveRegion(
                id="AR 3664",
                size_uhem=1200.0,
                mag_class="beta-gamma-delta",
                m_prob=0.42,
                x_prob=0.11,
                disk_x_pct=57.0,
                disk_y_pct=41.0,
            )
        ],
        solar_wind_l1=SeriesBand(
            times=[T0, T1],
            median=[450.0, 610.0],
            p10=[410.0, 540.0],
            p90=[500.0, 690.0],
        ),
        caveats=["Out-of-sample for Surya's 2011-2019 training era."],
    )
    parsed_solar = SolarStageOutput.model_validate_json(solar.model_dump_json(by_alias=True))
    assert parsed_solar == solar
    assert parsed_solar.model_dump(mode="json", by_alias=True)["flareForecast"]["mClassProb"] == [
        0.12,
        0.42,
    ]

    propagation = PropagationStageOutput(
        event_id="2024-05-10",
        generated_at=datetime(2024, 5, 10, 12, 1, tzinfo=UTC),
        weather=weather,
        v_l1_cross_check=VLL1CrossCheck(
            propagation_speed_kms=780.0,
            surya_speed_kms=760.0,
            delta_kms=20.0,
            agreement="agree",
        ),
    )
    assert (
        PropagationStageOutput.model_validate_json(propagation.model_dump_json(by_alias=True))
        == propagation
    )

    risk = RiskStageOutput(
        event_id="2024-05-10",
        generated_at=datetime(2024, 5, 10, 12, 2, tzinfo=UTC),
        assets=response.assets,
        asset_exposure=response.asset_exposure,
        actions=response.actions,
        alerts=response.alerts,
        uncertainty=response.uncertainty,
    )
    assert RiskStageOutput.model_validate_json(risk.model_dump_json(by_alias=True)) == risk


def test_flare_probability_bounds_on_stage_output():
    with pytest.raises(ValidationError):
        SolarFlareForecast(times=[T0], m_class_prob=[1.4], x_class_prob=[0.1])

    with pytest.raises(ValidationError):
        ActiveRegion(
            id="AR 3664",
            size_uhem=100.0,
            mag_class="beta",
            m_prob=1.2,
            x_prob=0.1,
            disk_x_pct=50.0,
            disk_y_pct=50.0,
        )
