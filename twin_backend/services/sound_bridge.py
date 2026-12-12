
from twin_backend.analysis.sound import analyze_scenario
from twin_backend.mqtt import topics


class SoundBridge:
    def __init__(self, mqtt_client):
        self.mqtt_client = mqtt_client

    def analyze_and_publish(
        self,
        scenario: str,
        seed: int | None = None,
    ):
        # Run Member 4 sound analysis
        result = analyze_scenario(scenario, seed=seed)

        # Extract outputs
        payload = result["payload"]
        finding = result["finding"]
        features = result["features"]

        # Publish canonical sound payload to MQTT
        self.mqtt_client.publish(
            topics.SOUND_FEATURES_TOPIC,
            payload,
        )

        return {
            "payload": payload,
            "finding": finding,
            "features": features,
        }
