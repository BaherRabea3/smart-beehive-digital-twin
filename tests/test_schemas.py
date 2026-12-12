
import pytest
from pydantic import ValidationError

from twin_backend.models.schemas import (
    TelemetryPayload,
    SoundFeaturesPayload,
    ActuatorsStatePayload,
)


def test_valid_telemetry():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:00Z",
        "temperatureC": 34.2,
        "humidityPct": 62.5,
        "weightKg": 28.4,
        "sequence": 105,
    }

    result = TelemetryPayload.model_validate(data)

    assert result.device_id == "hive-01"
    assert result.temperature_c == 34.2


def test_invalid_telemetry_temperature():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:00Z",
        "temperatureC": "hot",
        "humidityPct": 62.5,
        "weightKg": 28.4,
    }

    with pytest.raises(ValidationError):
        TelemetryPayload.model_validate(data)


def test_valid_sound_features():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:02Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.75,
        "soundStatus": "NORMAL",
        "soundLevel": 61.7,
    }

    result = SoundFeaturesPayload.model_validate(data)

    assert result.scenario == "normal"


def test_invalid_sound_scenario():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:02Z",
        "scenario": "unknown",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.75,
        "soundStatus": "NORMAL",
    }

    with pytest.raises(ValidationError):
        SoundFeaturesPayload.model_validate(data)


def test_valid_actuators_state():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:32:01Z",
        "fan": "ON",
        "led": "ON",
        "lastCommandId": "cmd-0001",
    }

    result = ActuatorsStatePayload.model_validate(data)

    assert result.fan == "ON"
    assert result.led == "ON"


def test_invalid_actuators_fan_state():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:32:01Z",
        "fan": "MAYBE",
        "led": "ON",
        "lastCommandId": "cmd-0001",
    }

    with pytest.raises(ValidationError):
        ActuatorsStatePayload.model_validate(data)


def test_sound_features_without_sound_level():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T09:34:32Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.01479,
        "soundStatus": "NORMAL",
    }

    result = SoundFeaturesPayload.model_validate(data)

    assert result.sound_level is None


def test_invalid_negative_spectral_energy():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T09:34:32Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": -0.5,
        "soundLevel": 61.7,
        "soundStatus": "NORMAL",
    }

    with pytest.raises(ValidationError):
        SoundFeaturesPayload.model_validate(data)


def test_invalid_sound_level():
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T09:34:32Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.01479,
        "soundLevel": 121,
        "soundStatus": "NORMAL",
    }

    with pytest.raises(ValidationError):
        SoundFeaturesPayload.model_validate(data)
