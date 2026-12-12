
import json

from twin_backend.mqtt.mqtt_client import MQTTClient
from twin_backend.mqtt import topics


def test_mqtt_telemetry_updates_hive_state():
    client = MQTTClient()

    payload = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:00Z",
        "temperatureC": 34.2,
        "humidityPct": 62.5,
        "weightKg": 28.4,
        "sequence": 105,
    }

    client.handle_message(
        topics.TELEMETRY_TOPIC,
        json.dumps(payload),
    )

    state = client.get_hive_state("hive-01")

    assert state.telemetry is not None
    assert state.telemetry.temperature_c == 34.2
    assert state.telemetry.humidity_pct == 62.5
    assert state.telemetry.weight_kg == 28.4


def test_mqtt_sound_features_update_hive_state():
    client = MQTTClient()

    payload = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:02Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.01479,
        "soundLevel": 61.7,
        "soundStatus": "NORMAL",
    }

    client.handle_message(
        topics.SOUND_FEATURES_TOPIC,
        json.dumps(payload),
    )

    state = client.get_hive_state("hive-01")

    assert state.sound_features is not None
    assert state.sound_features.dominant_frequency_hz == 220.0
    assert state.sound_features.sound_status == "NORMAL"


def test_mqtt_merges_telemetry_and_sound():
    client = MQTTClient()

    telemetry = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:00Z",
        "temperatureC": 34.2,
        "humidityPct": 62.5,
        "weightKg": 28.4,
    }

    sound = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:30:02Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.01479,
        "soundStatus": "NORMAL",
    }

    client.handle_message(topics.TELEMETRY_TOPIC, json.dumps(telemetry))
    client.handle_message(topics.SOUND_FEATURES_TOPIC, json.dumps(sound))

    state = client.get_hive_state("hive-01")

    assert state.telemetry is not None
    assert state.sound_features is not None
    assert state.telemetry.temperature_c == 34.2
    assert state.sound_features.sound_status == "NORMAL"


def test_mqtt_actuators_state_updates_hive_state():
    client = MQTTClient()

    payload = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-12T18:32:01Z",
        "fan": "ON",
        "led": "OFF",
        "lastCommandId": "cmd-0001",
    }

    client.handle_message(
        topics.ACTUATORS_STATE_TOPIC,
        json.dumps(payload),
    )

    state = client.get_hive_state("hive-01")

    assert state.actuators_state is not None
    assert state.actuators_state.fan == "ON"
    assert state.actuators_state.led == "OFF"
    assert state.actuators_state.last_command_id == "cmd-0001"
