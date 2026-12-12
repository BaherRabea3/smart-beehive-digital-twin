
from datetime import datetime, timezone

from twin_backend.models.schemas import (
    TelemetryPayload,
    SoundFeaturesPayload,
)
from twin_backend.services.hive_state_service import HiveStateService


def test_update_telemetry():
    service = HiveStateService()

    payload = TelemetryPayload(
        deviceId="hive-01",
        timestampUtc=datetime.now(timezone.utc),
        temperatureC=34.2,
        humidityPct=62.5,
        weightKg=28.4,
    )

    state = service.update_telemetry(payload)

    assert state.device_id == "hive-01"
    assert state.telemetry == payload
    assert state.sound_features is None
    assert state.last_updated_utc is not None


def test_update_sound_features():
    service = HiveStateService()

    payload = SoundFeaturesPayload(
        deviceId="hive-01",
        timestampUtc=datetime.now(timezone.utc),
        scenario="normal",
        dominantFrequencyHz=220.0,
        spectralEnergy=0.01479,
        soundLevel=61.7,
        soundStatus="NORMAL",
    )

    state = service.update_sound_features(payload)

    assert state.device_id == "hive-01"
    assert state.sound_features == payload
    assert state.telemetry is None
    assert state.last_updated_utc is not None


def test_telemetry_and_sound_are_merged():
    service = HiveStateService()

    telemetry = TelemetryPayload(
        deviceId="hive-01",
        timestampUtc=datetime.now(timezone.utc),
        temperatureC=34.2,
        humidityPct=62.5,
        weightKg=28.4,
    )

    sound = SoundFeaturesPayload(
        deviceId="hive-01",
        timestampUtc=datetime.now(timezone.utc),
        scenario="normal",
        dominantFrequencyHz=220.0,
        spectralEnergy=0.01479,
        soundLevel=61.7,
        soundStatus="NORMAL",
    )

    service.update_telemetry(telemetry)
    state = service.update_sound_features(sound)

    assert state.telemetry == telemetry
    assert state.sound_features == sound


def test_multiple_devices_have_separate_states():
    service = HiveStateService()

    state_1 = service.get_state("hive-01")
    state_2 = service.get_state("hive-02")

    assert state_1.device_id == "hive-01"
    assert state_2.device_id == "hive-02"
    assert state_1 is not state_2

def test_telemetry_history_keeps_all_readings_in_order():
    service = HiveStateService()

    readings = [
        {
            "deviceId": "hive-01",
            "timestampUtc": "2026-12-12T10:00:00Z",
            "temperatureC": 33.5,
            "humidityPct": 55.0,
            "weightKg": 25.0,
        },
        {
            "deviceId": "hive-01",
            "timestampUtc": "2026-12-12T10:15:00Z",
            "temperatureC": 34.0,
            "humidityPct": 57.0,
            "weightKg": 25.2,
        },
        {
            "deviceId": "hive-01",
            "timestampUtc": "2026-12-12T10:30:00Z",
            "temperatureC": 38.0,
            "humidityPct": 79.0,
            "weightKg": 26.5,
        },
    ]

    for reading in readings:
        payload = TelemetryPayload.model_validate(reading)
        service.update_telemetry(payload)

    history = service.get_telemetry_history("hive-01")

    assert len(history) == 3
    assert history[0]["weightKg"] == 25.0
    assert history[1]["weightKg"] == 25.2
    assert history[2]["weightKg"] == 26.5
    assert history[2]["temperatureC"] == 38.0