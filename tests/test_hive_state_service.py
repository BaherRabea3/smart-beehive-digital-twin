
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
