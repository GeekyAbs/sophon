import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from sophon.propagation import (
    EnlilArchiveError,
    EnlilParseError,
    load_cme_record,
    parse_cme_record,
)
from sophon.propagation.enlil import load_evo_l1_netcdf

EVENT_ID = "2024-05-10"
ACTIVITY_ID = "2024-05-08T05:36:00-CME-001"
FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "events"
    / EVENT_ID
    / "donki"
    / f"{ACTIVITY_ID}.json"
)


def _minimal_record(**overrides):
    record = {
        "activityID": ACTIVITY_ID,
        "startTime": "2024-05-08T05:36Z",
        "linkedEvents": [{"activityID": "2024-05-08T04:20:00-FLR-001"}],
        "cmeAnalyses": [
            {
                "isMostAccurate": True,
                "speed": 870.0,
                "halfAngle": 43.0,
                "latitude": -7.0,
                "longitude": 9.0,
                "enlilList": [
                    {
                        "estimatedShockArrivalTime": "2024-05-10T12:14Z",
                        "kp_90": 6,
                        "kp_135": 7,
                        "kp_180": 8,
                        "impactList": [{"location": "Earth", "arrivalTime": "2024-05-10T12:14Z"}],
                    }
                ],
            }
        ],
    }
    record.update(overrides)
    return record


def test_benchmark_fixture_extracts_cme_enlil_and_earth_impact():
    parsed = load_cme_record(FIXTURE)

    assert parsed.activity_id == ACTIVITY_ID
    assert parsed.start_time == datetime(2024, 5, 8, 5, 36, tzinfo=UTC)
    assert parsed.start_time.tzinfo is UTC
    assert parsed.speed_m_s == 870_000.0
    assert parsed.speed_kms == pytest.approx(870.0)
    assert parsed.half_angle_deg == 43.0
    assert parsed.latitude_deg == -7.0
    assert parsed.longitude_deg == 9.0
    assert parsed.linked_events == [
        "2024-05-08T04:20:00-FLR-001",
        "2024-05-05T06:00:00-HSS-001",
    ]
    assert parsed.linkedEvents == parsed.linked_events

    # The fixture has two analyses; only index 1 is flagged isMostAccurate.
    assert parsed.analysis_count == 2
    assert parsed.analysis_index == 1
    assert parsed.is_most_accurate is True
    assert parsed.analysis_selection_fallback is False

    assert parsed.enlil is not None
    assert parsed.enlil_available is True
    assert parsed.reduced_confidence is False
    assert parsed.enlil.estimated_shock_arrival_time == datetime(2024, 5, 10, 12, 14, tzinfo=UTC)
    assert parsed.enlil.shock_arrival_time == datetime(2024, 5, 10, 12, 14, tzinfo=UTC)
    assert parsed.enlil.kp_90 == 6.0
    assert parsed.enlil.kp_135 == 7.0
    assert parsed.enlil.kp_180 == 8.0

    earth = parsed.enlil.earth_impact
    assert earth is not None
    assert earth.location == "Earth"
    assert earth.arrival_time == datetime(2024, 5, 10, 12, 14, tzinfo=UTC)
    assert earth.is_earth is True

    stereo = parsed.enlil.impact_for("STEREO-A")
    assert stereo is not None
    assert stereo.location == "STEREO A"
    assert stereo.arrival_time == datetime(2024, 5, 10, 7, 28, tzinfo=UTC)
    assert parsed.enlil.impact_for("stereo-a") is stereo

    mars = parsed.enlil.impact_for("Mars")
    assert mars is not None
    assert mars.arrival_time == datetime(2024, 5, 11, 3, 40, tzinfo=UTC)
    assert parsed.enlil.impact_locations == ["Earth", "STEREO A", "Mars"]
    assert parsed.enlil.impacts == parsed.enlil.impact_list


def test_multiple_analyses_selects_most_accurate():
    record = _minimal_record(
        cmeAnalyses=[
            {"isMostAccurate": False, "speed": 500.0, "halfAngle": 20.0},
            {
                "isMostAccurate": True,
                "speed": 1200.0,
                "halfAngle": 55.0,
                "latitude": -10.0,
                "longitude": 4.0,
                "enlilList": [
                    {
                        "estimatedShockArrivalTime": "2024-05-10T15:00:00+00:00",
                        "kp_90": 5,
                    }
                ],
            },
            {"isMostAccurate": False, "speed": 900.0, "halfAngle": 30.0},
        ]
    )

    parsed = parse_cme_record(record)

    assert parsed.analysis_count == 3
    assert parsed.analysis_index == 1
    assert parsed.is_most_accurate is True
    assert parsed.speed_m_s == 1_200_000.0
    assert parsed.half_angle_deg == 55.0
    assert parsed.enlil is not None
    assert parsed.enlil.estimated_shock_arrival_time == datetime(2024, 5, 10, 15, 0, tzinfo=UTC)
    assert parsed.analysis_selection_fallback is False
    assert parsed.fallback_flags == []


def test_no_flagged_analysis_falls_back_to_first_with_flag():
    record = _minimal_record(
        cmeAnalyses=[
            {"isMostAccurate": False, "speed": 400.0, "halfAngle": 20.0},
            {"isMostAccurate": False, "speed": 900.0, "halfAngle": 40.0},
        ]
    )

    parsed = parse_cme_record(record)

    assert parsed.analysis_index == 0
    assert parsed.speed_m_s == 400_000.0
    assert parsed.analysis_selection_fallback is True
    assert "analysis_selection_fallback" in parsed.fallback_flags
    assert parsed.reduced_confidence is True
    assert "isMostAccurate" in " ".join(parsed.warnings)


def test_multiple_flagging_analyses_picks_first_and_records_ambiguity():
    record = _minimal_record(
        cmeAnalyses=[
            {"isMostAccurate": True, "speed": 600.0},
            {"isMostAccurate": True, "speed": 700.0},
        ]
    )

    parsed = parse_cme_record(record)

    assert parsed.analysis_index == 0
    assert parsed.speed_m_s == 600_000.0
    assert "multiple_most_accurate_analyses" in parsed.fallback_flags
    assert parsed.reduced_confidence is True


def test_missing_enlil_list_parses_cleanly_with_explicit_fallback_flag():
    record = _minimal_record(
        cmeAnalyses=[
            {
                "isMostAccurate": True,
                "speed": 870.0,
                "halfAngle": 43.0,
                "latitude": -7.0,
                "longitude": 9.0,
            }
        ]
    )

    parsed = parse_cme_record(record)

    assert parsed.enlil is None
    assert parsed.enlil_available is False
    assert parsed.reduced_confidence is True
    assert "missing_enlil_list" in parsed.fallback_flags
    assert "missing_enlil_list" in parsed.confidence_reasons
    assert "enlilList" in parsed.missing_fields
    assert any("enlilList" in warning for warning in parsed.warnings)
    assert parsed.speed_m_s == 870_000.0


def test_empty_enlil_list_is_handled_explicitly():
    record = _minimal_record()
    record["cmeAnalyses"][0]["enlilList"] = []

    parsed = parse_cme_record(record)

    assert parsed.enlil is None
    assert parsed.enlil_available is False
    assert "empty_enlil_list" in parsed.fallback_flags
    assert parsed.reduced_confidence is True


def test_empty_record_does_not_raise_key_error_or_index_error():
    parsed = parse_cme_record({})

    assert parsed.activity_id is None
    assert parsed.start_time is None
    assert parsed.speed_m_s is None
    assert parsed.half_angle_deg is None
    assert parsed.latitude_deg is None
    assert parsed.longitude_deg is None
    assert parsed.linked_events == []
    assert parsed.enlil is None
    assert parsed.enlil_available is False
    assert parsed.reduced_confidence is True
    assert "missing_cme_analyses" in parsed.fallback_flags
    assert "missing_enlil_list" in parsed.fallback_flags
    assert "startTime" in parsed.missing_fields
    assert "linkedEvents" in parsed.missing_fields


def test_odd_fields_are_ignored_with_warnings_instead_of_crashing():
    record = _minimal_record(
        startTime="not-a-timestamp",
        activeRegionNum="abc",
        linkedEvents=[{"nope": 1}, "2024-05-08T04:20:00-FLR-001", 42],
        cmeAnalyses=[
            "not-an-object",
            {
                "isMostAccurate": "true",
                "speed": "not-a-number",
                "halfAngle": None,
                "latitude": {"bad": True},
                "longitude": 9.0,
                "time21_5": "bad-date",
                "enlilList": [
                    {
                        "estimatedShockArrivalTime": "still-bad",
                        "kp_90": "unknown",
                        "kp_135": None,
                        "kp_180": float("inf"),
                        "impactList": [
                            "bad-entry",
                            {"location": "Mars", "arrivalTime": "bad-time"},
                            {},
                        ],
                    }
                ],
            },
        ],
    )

    parsed = parse_cme_record(record)

    assert parsed.start_time is None
    assert parsed.active_region_num is None
    assert parsed.speed_m_s is None
    assert parsed.half_angle_deg is None
    assert parsed.latitude_deg is None
    assert parsed.longitude_deg == 9.0
    assert parsed.analysis_index == 1
    assert parsed.analysis_count == 2
    assert parsed.linked_events == ["2024-05-08T04:20:00-FLR-001"]
    assert parsed.enlil is not None
    assert parsed.enlil.estimated_shock_arrival_time is None
    assert parsed.enlil.kp_90 is None
    assert parsed.enlil.kp_135 is None
    assert parsed.enlil.kp_180 is None
    assert len(parsed.enlil.impact_list) == 1
    assert parsed.enlil.impact_list[0].location == "Mars"
    assert parsed.enlil.impact_list[0].arrival_time is None
    assert "missing_enlil_shock_arrival" in parsed.fallback_flags
    assert parsed.reduced_confidence is True
    assert parsed.warnings


def test_wrong_shaped_analyses_and_enlil_do_not_raise():
    parsed = parse_cme_record(
        {
            "activityID": ACTIVITY_ID,
            "startTime": "2024-05-08T05:36:00+02:00",
            "cmeAnalyses": [
                {
                    "isMostAccurate": True,
                    "speed": 700,
                    "enlilList": {"not": "valid-for-shock"},
                }
            ],
        }
    )
    assert parsed.start_time == datetime(2024, 5, 8, 3, 36, tzinfo=UTC)
    assert parsed.start_time.tzinfo is UTC
    assert parsed.speed_m_s == 700_000.0
    assert parsed.enlil is not None
    assert parsed.enlil.estimated_shock_arrival_time is None
    assert parsed.enlil.impact_list == []

    parsed_bad_analyses = parse_cme_record(
        {
            "activityID": ACTIVITY_ID,
            "startTime": "2024-05-08T05:36:00Z",
            "cmeAnalyses": "not-a-list",
        }
    )
    assert parsed_bad_analyses.enlil is None
    assert "invalid_cme_analyses" in parsed_bad_analyses.fallback_flags

    parsed_bad_enlil = parse_cme_record(
        {
            "activityID": ACTIVITY_ID,
            "cmeAnalyses": [
                {
                    "isMostAccurate": True,
                    "speed": 700,
                    "enlilList": 123,
                }
            ],
        }
    )
    assert parsed_bad_enlil.enlil is None
    assert "invalid_enlil_list" in parsed_bad_enlil.fallback_flags


def test_naive_timestamp_is_treated_as_utc():
    record = _minimal_record(
        startTime="2024-05-08T05:36:00",
        cmeAnalyses=[
            {
                "isMostAccurate": True,
                "speed": 870,
                "enlilList": [
                    {
                        "estimatedShockArrivalTime": "2024-05-10T12:14:00",
                        "kp_90": 6,
                    }
                ],
            }
        ],
    )

    parsed = parse_cme_record(record)

    assert parsed.start_time == datetime(2024, 5, 8, 5, 36, tzinfo=UTC)
    assert parsed.enlil is not None
    assert parsed.enlil.estimated_shock_arrival_time == datetime(2024, 5, 10, 12, 14, tzinfo=UTC)
    assert parsed.enlil.kp_90 == 6.0


def test_non_mapping_record_raises_clear_parse_error():
    with pytest.raises(EnlilParseError, match="JSON object/mapping"):
        parse_cme_record([])  # type: ignore[arg-type]


def test_load_cme_record_supports_donki_list_and_activity_selection(tmp_path):
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    other = _minimal_record(activityID="2024-05-09T00:00:00-CME-002")
    path = tmp_path / "cme-list.json"
    path.write_text(json.dumps([other, raw]), encoding="utf-8")

    parsed = load_cme_record(path, activity_id=ACTIVITY_ID)
    assert parsed.activity_id == ACTIVITY_ID
    assert parsed.analysis_index == 1

    with pytest.raises(EnlilParseError, match="No DONKI CME record"):
        load_cme_record(path, activity_id="missing-event")

    with pytest.raises(EnlilParseError, match="pass activity_id"):
        load_cme_record(path)

    single = tmp_path / "cme-single.json"
    single.write_text(json.dumps([raw]), encoding="utf-8")
    assert load_cme_record(single).activity_id == ACTIVITY_ID

    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(EnlilParseError, match="Invalid DONKI CME JSON"):
        load_cme_record(broken)

    with pytest.raises(EnlilParseError, match="Cannot read DONKI CME JSON"):
        load_cme_record(tmp_path / "missing.json")


def test_optional_evo_l1_helper_fails_clearly_without_file(tmp_path):
    with pytest.raises(EnlilArchiveError, match="not found"):
        load_evo_l1_netcdf(tmp_path / "evo.l1.nc")
