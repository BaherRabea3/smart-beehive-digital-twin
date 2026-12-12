
from twin_backend.services import sound_bridge
from twin_backend.services.sound_bridge import SoundBridge
from twin_backend.mqtt import topics


class FakeMQTTClient:
    def __init__(self):
        self.published_messages = []

    def publish(self, topic, payload):
        self.published_messages.append({
            "topic": topic,
            "payload": payload,
        })


def test_sound_bridge_publishes_analysis_result(monkeypatch):
    expected_payload = {
        "deviceId": "hive-01",
        "scenario": "normal",
        "soundStatus": "NORMAL",
    }

    expected_finding = {"status": "NORMAL"}
    expected_features = {"dominantFrequencyHz": 220.0}

    def fake_analyze_scenario(scenario, seed=None):
        assert scenario == "normal"
        assert seed == 42

        return {
            "payload": expected_payload,
            "finding": expected_finding,
            "features": expected_features,
        }

    monkeypatch.setattr(
        sound_bridge,
        "analyze_scenario",
        fake_analyze_scenario,
    )

    mqtt_client = FakeMQTTClient()
    bridge = SoundBridge(mqtt_client)

    result = bridge.analyze_and_publish("normal", seed=42)

    assert result["payload"] == expected_payload
    assert result["finding"] == expected_finding
    assert result["features"] == expected_features

    assert len(mqtt_client.published_messages) == 1
    assert mqtt_client.published_messages[0]["topic"] == topics.SOUND_FEATURES_TOPIC
    assert mqtt_client.published_messages[0]["payload"] == expected_payload
