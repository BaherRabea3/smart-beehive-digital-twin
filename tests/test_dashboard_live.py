"""M7 read-only live integration tests (SQLite-backed provider)."""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest

from dashboard.data_provider import NoLiveDataError
from dashboard.sqlite_provider import SQLiteReadOnlyProvider
from twin_backend.mqtt import topics
from twin_backend.mqtt.mqtt_client import MQTTClient


def _telemetry(ts, temp, hum, weight, seq=None):
    data = {
        "deviceId": "hive-01",
        "timestampUtc": ts,
        "temperatureC": temp,
        "humidityPct": hum,
        "weightKg": weight,
    }
    if seq is not None:
        data["sequence"] = seq
    return json.dumps(data)


def _sound(ts, scenario="abnormal"):
    abnormal = scenario != "normal"
    return json.dumps(
        {
            "deviceId": "hive-01",
            "timestampUtc": ts,
            "scenario": scenario,
            "dominantFrequencyHz": 360.0 if abnormal else 220.0,
            "spectralEnergy": 0.072361 if abnormal else 0.01479,
            "soundLevel": 68.64 if abnormal else 61.7,
            "soundStatus": "ABNORMAL" if abnormal else "NORMAL",
        }
    )


@pytest.fixture
def backend():
    client = MQTTClient()
    client.publish = Mock()  # no broker in tests
    return client


def test_empty_database_raises_no_live_data():
    provider = SQLiteReadOnlyProvider()
    with pytest.raises(NoLiveDataError):
        provider.get_dashboard_snapshot("hive-01", "live")


def test_live_snapshot_matches_backend_output(backend):
    backend.handle_message(topics.SOUND_FEATURES_TOPIC, _sound("2026-12-12T10:00:01Z"))
    backend.handle_message(
        topics.TELEMETRY_TOPIC, _telemetry("2026-12-12T10:00:00Z", 33.5, 55.0, 25.0, 1)
    )
    backend.handle_message(
        topics.TELEMETRY_TOPIC, _telemetry("2026-12-12T10:15:00Z", 38.0, 79.0, 25.2, 2)
    )
    backend.handle_message(
        topics.ACTUATORS_STATE_TOPIC,
        json.dumps(
            {
                "deviceId": "hive-01",
                "timestampUtc": "2026-12-12T10:15:02Z",
                "fan": "ON",
                "led": "OFF",
                "lastCommandId": "cmd-0001",
            }
        ),
    )

    provider = SQLiteReadOnlyProvider()
    snap = provider.get_dashboard_snapshot("hive-01", "ignored")

    assert snap.data_mode == "BACKEND_LIVE"
    assert snap.scenario.key == "live"
    # chronological order (storage returns newest first)
    assert [p.timestamp_utc for p in snap.telemetry_history] == [
        "2026-12-12T10:00:00Z",
        "2026-12-12T10:15:00Z",
    ]
    assert snap.latest_state.latest_telemetry.temperature_c == 38.0

    expected = backend.analyze_hive("hive-01")["assessment"]
    assert snap.assessment.health_index == expected["healthIndex"]
    assert snap.assessment.colony_status == expected["colonyStatus"]
    assert snap.assessment.swarming_risk == expected["swarmingRisk"]
    assert set(snap.assessment.risk_factors) == set(expected["riskFactors"])
    assert snap.assessment.is_experimental is True

    expected_types = {a["alertType"] for a in backend.analyze_hive("hive-01")["alerts"]}
    assert {a.alert_type for a in snap.alerts} == expected_types

    assert snap.sound_data.is_synthetic is True
    assert snap.sound_data.sound_status == "ABNORMAL"
    assert len(snap.sound_data.plot_data.frequencies_hz) > 0

    assert snap.confirmed_actuator_state.fan == "ON"
    assert snap.confirmed_actuator_state.led == "OFF"
    assert snap.confirmed_actuator_state.last_command_id == "cmd-0001"
    assert snap.confirmed_actuator_state.confirmed_by_esp32 is True


def test_possible_swarming_alert_carries_its_factors(backend):
    backend.handle_message(topics.SOUND_FEATURES_TOPIC, _sound("2026-12-12T10:00:01Z"))
    backend.handle_message(
        topics.TELEMETRY_TOPIC, _telemetry("2026-12-12T10:00:00Z", 34.0, 60.0, 28.4)
    )
    backend.handle_message(
        topics.TELEMETRY_TOPIC, _telemetry("2026-12-12T10:15:00Z", 34.0, 60.0, 26.4)
    )

    snap = SQLiteReadOnlyProvider().get_dashboard_snapshot("hive-01", "x")

    assert snap.assessment.swarming_risk == "HIGH"
    assert snap.assessment.weight_trend == "DECREASING"
    swarming = next(a for a in snap.alerts if a.alert_type == "POSSIBLE_SWARMING")
    assert set(swarming.risk_factors) == {"SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND"}


def test_missing_actuator_state_is_unknown_not_guessed(backend):
    backend.handle_message(topics.SOUND_FEATURES_TOPIC, _sound("2026-12-12T10:00:01Z", "normal"))
    backend.handle_message(
        topics.TELEMETRY_TOPIC, _telemetry("2026-12-12T10:00:00Z", 34.0, 60.0, 25.0)
    )

    state = SQLiteReadOnlyProvider().get_confirmed_actuator_state("hive-01")

    assert state.fan == "UNKNOWN" and state.led == "UNKNOWN"
    assert state.confirmed_by_esp32 is False


def test_live_provider_cannot_send_commands():
    provider = SQLiteReadOnlyProvider()
    assert provider.supports_control is False
    with pytest.raises(NotImplementedError):
        provider.request_actuator_control("hive-01", "ON", "ON", "TEST")


def test_live_provider_does_not_write_to_database(backend):
    from twin_backend.storage import database

    backend.handle_message(topics.SOUND_FEATURES_TOPIC, _sound("2026-12-12T10:00:01Z", "normal"))
    backend.handle_message(
        topics.TELEMETRY_TOPIC, _telemetry("2026-12-12T10:00:00Z", 34.0, 60.0, 25.0)
    )

    def counts():
        with database.get_connection() as conn:
            return [
                conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in (
                    "telemetry_readings",
                    "sound_features",
                    "health_assessments",
                    "alerts",
                    "actuator_states",
                )
            ]

    before = counts()
    SQLiteReadOnlyProvider().get_dashboard_snapshot("hive-01", "x")
    assert counts() == before
