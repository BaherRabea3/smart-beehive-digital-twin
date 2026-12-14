from datetime import date, datetime, timedelta, timezone
import json

import pytest

from twin_backend.storage import database, reporting


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test_report.db")
    database.init_db()


def _save(ts, temp=34.0, hum=60.0, weight=28.0, device="hive-01"):
    database.save_telemetry({
        "deviceId": device,
        "timestampUtc": ts,
        "temperatureC": temp,
        "humidityPct": hum,
        "weightKg": weight,
    })


def test_day_bounds_from_string_and_date():
    expected = (date(2026, 12, 13), "2026-12-13T00:00:00", "2026-12-14T00:00:00")
    assert reporting._day_bounds("2026-12-13") == expected
    assert reporting._day_bounds(date(2026, 12, 13)) == expected


@pytest.mark.parametrize(
    "bad", ["2026-13-40", "12/12/2026", "", None, 20261212, datetime(2026, 12, 12, 1, 0)]
)
def test_day_bounds_rejects_invalid_dates(bad):
    with pytest.raises(ValueError):
        reporting._day_bounds(bad)


def test_telemetry_summary_statistics(test_db):
    _save("2026-12-13T10:00:00Z", temp=34.0, hum=55.0, weight=28.0)
    _save("2026-12-13T11:00:00Z", temp=36.0, hum=65.0, weight=28.5)
    _save("2026-12-13T12:00:00Z", temp=38.0, hum=75.0, weight=29.0)

    summary = reporting.get_telemetry_summary("2026-12-13")

    assert summary["readingCount"] == 3
    assert summary["firstTimestampUtc"] == "2026-12-13T10:00:00Z"
    assert summary["lastTimestampUtc"] == "2026-12-13T12:00:00Z"
    assert summary["temperatureC"] == {"min": 34.0, "avg": 36.0, "max": 38.0}
    assert summary["humidityPct"] == {"min": 55.0, "avg": 65.0, "max": 75.0}
    assert summary["weightKg"]["start"] == 28.0
    assert summary["weightKg"]["end"] == 29.0
    assert summary["weightKg"]["delta"] == pytest.approx(1.0)


def test_weight_start_end_follow_time_not_insert_order(test_db):
    _save("2026-12-13T12:00:00Z", weight=30.0)
    _save("2026-12-13T10:00:00Z", weight=28.0)

    weight = reporting.get_telemetry_summary("2026-12-13")["weightKg"]

    assert weight["start"] == 28.0
    assert weight["end"] == 30.0
    assert weight["delta"] == pytest.approx(2.0)


def test_summary_respects_day_boundaries_and_device(test_db):
    _save("2026-12-12T23:59:59Z", temp=20.0)              # previous day
    _save("2026-12-13T00:00:00Z", temp=30.0)              # first moment of the day
    _save("2026-12-13T00:00:00.500Z", temp=32.0)          # fractional seconds
    _save("2026-12-13T23:59:59Z", temp=34.0)              # last moment of the day
    _save("2026-12-14T00:00:00Z", temp=50.0)              # next day
    _save("2026-12-13T12:00:00Z", temp=99.0, device="hive-02")  # other device

    summary = reporting.get_telemetry_summary("2026-12-13")

    assert summary["readingCount"] == 3
    assert summary["temperatureC"]["min"] == 30.0
    assert summary["temperatureC"]["max"] == 34.0


def test_summary_with_no_data_returns_empty_structure(test_db):
    summary = reporting.get_telemetry_summary("2026-12-13")

    assert summary["readingCount"] == 0
    assert summary["firstTimestampUtc"] is None
    assert summary["temperatureC"] is None
    assert summary["humidityPct"] is None
    assert summary["weightKg"] is None


def _save_assessment(ts, index=95, status="HEALTHY", risk="LOW",
                     summary="ok", device="hive-01"):
    database.save_assessment({
        "deviceId": device,
        "timestampUtc": ts,
        "healthIndex": index,
        "colonyStatus": status,
        "swarmingRisk": risk,
        "summary": summary,
    })


def _save_alert(ts, severity="WARNING", alert_type="HIGH_TEMPERATURE",
                message="msg", device="hive-01"):
    database.save_alert({
        "deviceId": device,
        "timestampUtc": ts,
        "severity": severity,
        "alertType": alert_type,
        "message": message,
    })


def test_latest_assessment_is_latest_by_time_inside_the_day(test_db):
    _save_assessment("2026-12-13T12:00:00Z", index=70, status="WARNING",
                     risk="MEDIUM", summary="latest of the day")
    _save_assessment("2026-12-13T09:00:00Z", index=100)               # earlier, inserted later
    _save_assessment("2026-12-14T00:00:00Z", index=10, status="CRITICAL")  # next day
    _save_assessment("2026-12-13T13:00:00Z", index=1, device="hive-02")    # other device

    latest = reporting.get_latest_assessment("2026-12-13")

    assert latest == {
        "timestampUtc": "2026-12-13T12:00:00Z",
        "healthIndex": 70,
        "colonyStatus": "WARNING",
        "swarmingRisk": "MEDIUM",
        "summary": "latest of the day",
    }


def test_latest_assessment_is_none_without_data(test_db):
    _save_assessment("2026-12-12T23:59:59Z")  # only the previous day has data

    assert reporting.get_latest_assessment("2026-12-13") is None


def test_alerts_summary_groups_by_type_and_orders_by_severity(test_db):
    _save_alert("2026-12-13T10:00:00Z", "WARNING", "HIGH_TEMPERATURE", "first")
    _save_alert("2026-12-13T11:00:00Z", "WARNING", "HIGH_TEMPERATURE", "second")
    _save_alert("2026-12-13T12:00:00Z", "WARNING", "HIGH_TEMPERATURE", "third")
    _save_alert("2026-12-13T11:30:00Z", "CRITICAL", "SUDDEN_WEIGHT_LOSS", "drop")
    _save_alert("2026-12-13T09:00:00Z", "WARNING", "ABNORMAL_SOUND", "sound")

    summary = reporting.get_alerts_summary("2026-12-13")

    assert summary["totalCount"] == 5
    assert summary["criticalCount"] == 1
    assert summary["warningCount"] == 4

    # CRITICAL first, then WARNING sorted by alert type.
    assert [(g["severity"], g["alertType"]) for g in summary["byType"]] == [
        ("CRITICAL", "SUDDEN_WEIGHT_LOSS"),
        ("WARNING", "ABNORMAL_SOUND"),
        ("WARNING", "HIGH_TEMPERATURE"),
    ]

    temperature = summary["byType"][2]
    assert temperature["count"] == 3
    assert temperature["firstTimestampUtc"] == "2026-12-13T10:00:00Z"
    assert temperature["lastTimestampUtc"] == "2026-12-13T12:00:00Z"
    assert temperature["latestMessage"] == "third"


def test_alerts_summary_respects_day_and_device(test_db):
    _save_alert("2026-12-12T23:59:59Z", alert_type="PREVIOUS_DAY")
    _save_alert("2026-12-13T00:00:00Z", alert_type="HIGH_HUMIDITY")
    _save_alert("2026-12-14T00:00:00Z", alert_type="NEXT_DAY")
    _save_alert("2026-12-13T12:00:00Z", alert_type="OTHER_DEVICE", device="hive-02")

    summary = reporting.get_alerts_summary("2026-12-13")

    assert summary["totalCount"] == 1
    assert [g["alertType"] for g in summary["byType"]] == ["HIGH_HUMIDITY"]


def test_alerts_summary_with_no_alerts(test_db):
    summary = reporting.get_alerts_summary("2026-12-13")

    assert summary == {
        "totalCount": 0,
        "criticalCount": 0,
        "warningCount": 0,
        "byType": [],
    }

def _save_actuator(ts, fan="OFF", led="OFF", command_id="cmd-001", device="hive-01"):
    database.save_actuator_state({
        "deviceId": device,
        "timestampUtc": ts,
        "fan": fan,
        "led": led,
        "lastCommandId": command_id,
    })


def test_actuator_events_record_only_real_changes(test_db):
    _save_actuator("2026-12-13T10:00:00Z", "OFF", "OFF", "cmd-001")
    _save_actuator("2026-12-13T10:05:00Z", "OFF", "OFF", "cmd-002")  # repeated state
    _save_actuator("2026-12-13T11:00:00Z", "ON", "ON", "cmd-003")
    _save_actuator("2026-12-13T12:00:00Z", "ON", "OFF", "cmd-004")

    result = reporting.get_actuator_events("2026-12-13")

    assert result["recordCount"] == 4
    assert result["eventCount"] == 3
    assert [(e["fan"], e["led"]) for e in result["events"]] == [
        ("OFF", "OFF"), ("ON", "ON"), ("ON", "OFF"),
    ]
    assert result["events"][1]["previousFan"] == "OFF"
    assert result["events"][1]["previousLed"] == "OFF"
    assert result["events"][1]["commandId"] == "cmd-003"
    assert result["latestState"] == {
        "timestampUtc": "2026-12-13T12:00:00Z",
        "fan": "ON",
        "led": "OFF",
        "commandId": "cmd-004",
    }


def test_first_record_without_earlier_state_is_an_initial_event(test_db):
    _save_actuator("2026-12-13T10:00:00Z", "OFF", "OFF")

    result = reporting.get_actuator_events("2026-12-13")

    assert result["eventCount"] == 1
    assert result["events"][0]["previousFan"] is None
    assert result["events"][0]["previousLed"] is None


def test_first_record_matching_previous_day_state_is_not_an_event(test_db):
    _save_actuator("2026-12-12T23:00:00Z", "ON", "OFF", "cmd-old")
    _save_actuator("2026-12-13T08:00:00Z", "ON", "OFF", "cmd-same")  # unchanged
    _save_actuator("2026-12-13T09:00:00Z", "OFF", "OFF", "cmd-new")

    result = reporting.get_actuator_events("2026-12-13")

    assert result["recordCount"] == 2
    assert result["eventCount"] == 1
    assert result["events"][0]["fan"] == "OFF"
    assert result["events"][0]["previousFan"] == "ON"
    assert result["events"][0]["commandId"] == "cmd-new"


def test_actuator_events_respect_day_and_device(test_db):
    _save_actuator("2026-12-13T00:00:00Z", "ON", "ON", "cmd-in")
    _save_actuator("2026-12-14T00:00:00Z", "OFF", "OFF", "cmd-next-day")
    _save_actuator("2026-12-13T12:00:00Z", "OFF", "ON", "cmd-other", device="hive-02")

    result = reporting.get_actuator_events("2026-12-13")

    assert result["recordCount"] == 1
    assert result["events"][0]["commandId"] == "cmd-in"
    assert result["latestState"]["commandId"] == "cmd-in"


def test_actuator_events_with_no_data(test_db):
    assert reporting.get_actuator_events("2026-12-13") == {
        "recordCount": 0,
        "eventCount": 0,
        "latestState": None,
        "events": [],
    }

FIXED_NOW = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc)


def test_full_daily_report(test_db):
    _save("2026-12-13T10:00:00Z", temp=34.0, hum=55.0, weight=28.0)
    _save("2026-12-13T11:00:00Z", temp=38.0, hum=65.0, weight=27.0)
    _save_assessment("2026-12-13T11:00:00Z", index=85, status="WARNING",
                     risk="LOW", summary="high temperature")
    _save_alert("2026-12-13T11:00:00Z", "WARNING", "HIGH_TEMPERATURE", "hot")
    _save_actuator("2026-12-13T11:01:00Z", "ON", "OFF", "cmd-010")

    report = reporting.generate_daily_report(
        "2026-12-13", generated_at=FIXED_NOW
    )

    assert report["reportDate"] == "2026-12-13"
    assert report["deviceId"] == "hive-01"
    assert report["timezone"] == "UTC"
    assert report["generatedAtUtc"] == "2026-12-14T09:00:00Z"
    assert report["hasData"] is True
    assert report["notes"] == []

    assert report["telemetry"]["readingCount"] == 2
    assert report["telemetry"]["weightKg"]["delta"] == pytest.approx(-1.0)
    assert report["latestAssessment"]["healthIndex"] == 85
    assert report["alerts"]["totalCount"] == 1
    assert report["actuators"]["latestState"]["fan"] == "ON"
    assert len(report["disclaimers"]) == 3

    json.dumps(report)  # the report must be JSON-serializable


def test_report_for_empty_day_has_notes_and_no_data(test_db):
    report = reporting.generate_daily_report("2026-12-13", generated_at=FIXED_NOW)

    assert report["hasData"] is False
    assert report["latestAssessment"] is None
    assert report["telemetry"]["readingCount"] == 0
    assert report["alerts"]["totalCount"] == 0
    assert report["actuators"]["recordCount"] == 0
    assert len(report["notes"]) == 4
    json.dumps(report)


def test_report_with_partial_data_only_notes_missing_sections(test_db):
    _save("2026-12-13T10:00:00Z")

    report = reporting.generate_daily_report("2026-12-13", generated_at=FIXED_NOW)

    assert report["hasData"] is True
    assert report["telemetry"]["readingCount"] == 1
    assert len(report["notes"]) == 3
    assert not any("telemetry" in note for note in report["notes"])


def test_report_accepts_date_object_and_other_device(test_db):
    _save("2026-12-13T10:00:00Z", device="hive-02")

    report = reporting.generate_daily_report(
        date(2026, 12, 13), device_id="hive-02", generated_at=FIXED_NOW
    )

    assert report["deviceId"] == "hive-02"
    assert report["telemetry"]["readingCount"] == 1
    assert reporting.generate_daily_report(
        "2026-12-13", generated_at=FIXED_NOW
    )["hasData"] is False


def test_report_converts_generated_at_to_utc(test_db):
    cairo = timezone(timedelta(hours=2))
    moment = datetime(2026, 12, 14, 11, 0, 0, tzinfo=cairo)

    report = reporting.generate_daily_report("2026-12-13", generated_at=moment)

    assert report["generatedAtUtc"] == "2026-12-14T09:00:00Z"


def test_report_rejects_invalid_input(test_db):
    with pytest.raises(ValueError):
        reporting.generate_daily_report("not-a-date")

    with pytest.raises(ValueError):
        reporting.generate_daily_report(
            "2026-12-13", generated_at=datetime(2026, 12, 14, 9, 0, 0)
        )

def test_format_report_text_full_report(test_db):
    _save("2026-12-13T10:00:00Z", temp=34.0, hum=55.0, weight=28.0)
    _save("2026-12-13T11:00:00Z", temp=38.0, hum=65.0, weight=27.0)
    _save_assessment("2026-12-13T11:00:00Z", index=85, status="WARNING",
                     risk="LOW", summary="high temperature")
    _save_alert("2026-12-13T11:00:00Z", "WARNING", "HIGH_TEMPERATURE", "hot")
    _save_actuator("2026-12-13T11:01:00Z", "ON", "OFF", "cmd-010")

    report = reporting.generate_daily_report("2026-12-13", generated_at=FIXED_NOW)
    text = reporting.format_report_text(report)

    assert "DAILY COLONY HEALTH SUMMARY" in text
    assert "Hive: hive-01 | Date: 2026-12-13 (UTC)" in text
    assert "Generated at: 2026-12-14T09:00:00Z" in text
    assert "Readings: 2" in text
    assert "min 34.0 / avg 36.0 / max 38.0 C" in text
    assert "28.0 -> 27.0 kg (-1.000 kg)" in text
    assert "Health Index: 85" in text
    assert "Colony status: WARNING" in text
    assert "[WARNING] HIGH_TEMPERATURE x1" in text
    assert "fan n/a -> ON, led n/a -> OFF (command cmd-010)" in text
    assert "Latest state: fan ON, led OFF" in text
    assert "SIMULATED" in text
    assert "NOTES" not in text
    assert text.endswith("\n")


def test_format_report_text_for_empty_day(test_db):
    report = reporting.generate_daily_report("2026-12-13", generated_at=FIXED_NOW)
    text = reporting.format_report_text(report)

    assert "No telemetry readings stored." in text
    assert "No assessment stored." in text
    assert "Stored alerts: 0" in text
    assert "State records: 0" in text
    assert "NOTES" in text
    assert "No telemetry readings were stored for this day." in text
    assert "DISCLAIMERS" in text