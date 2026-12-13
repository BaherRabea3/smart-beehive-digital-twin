
import json
import logging

import paho.mqtt.client as mqtt
from twin_backend.storage import database
from pydantic import ValidationError

from twin_backend.mqtt import topics
from twin_backend.models.schemas import (
    TelemetryPayload,
    SoundFeaturesPayload,
    ActuatorsStatePayload,
)
from twin_backend.services.hive_state_service import HiveStateService
from twin_backend.services.analysis_service import AnalysisService


logger = logging.getLogger(__name__)


class MQTTClient:
    def __init__(self, broker_host="localhost", broker_port=1883):
        self.broker_host = broker_host
        self.broker_port = broker_port

        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="smart-beehive-backend",
            protocol=mqtt.MQTTv311,
        )

        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect

        self.state_service = HiveStateService()
        self.analysis_service = AnalysisService(self.state_service)

        self.schemas = {
            topics.TELEMETRY_TOPIC: TelemetryPayload,
            topics.SOUND_FEATURES_TOPIC: SoundFeaturesPayload,
            topics.ACTUATORS_STATE_TOPIC: ActuatorsStatePayload,
        }

    def connect(self):
        self.client.connect(
            self.broker_host,
            self.broker_port,
            keepalive=60,
        )
        self.client.loop_start()

    def subscribe(self, topic):
        result = self.client.subscribe(topic)

        if result[0] == mqtt.MQTT_ERR_SUCCESS:
            logger.info("Subscribed to topic: %s", topic)
        else:
            logger.error("Failed to subscribe to topic: %s", topic)

    def publish(self, topic, payload):
        message = json.dumps(payload)
        result = self.client.publish(topic, message)

        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            logger.info("Message published to: %s", topic)
        else:
            logger.error("Failed to publish message to: %s", topic)

    def handle_message(self, topic, payload):
        data = json.loads(payload)

        if not isinstance(data, dict):
            raise ValueError("MQTT payload must be a JSON object")

        schema = self.schemas.get(topic)

        if schema is None:
            logger.warning("Received message from unknown topic: %s", topic)
            return data

        validated_data = schema.model_validate(data)

                # Persist validated incoming data in SQLite
        storage_data = validated_data.model_dump(
            by_alias=True,
            mode="json",
        )

        if topic == topics.TELEMETRY_TOPIC:
            database.save_telemetry(storage_data)

        elif topic == topics.SOUND_FEATURES_TOPIC:
            database.save_sound_features(storage_data)

        elif topic == topics.ACTUATORS_STATE_TOPIC:
            database.save_actuator_state(storage_data)

        if topic == topics.TELEMETRY_TOPIC:
            state = self.state_service.update_telemetry(validated_data)

        elif topic == topics.SOUND_FEATURES_TOPIC:
            state = self.state_service.update_sound_features(validated_data)

        elif topic == topics.ACTUATORS_STATE_TOPIC:
            state = self.state_service.update_actuators_state(validated_data)

        else:
            state = None

        logger.info(
            "Valid message received from %s: %s",
            topic,
            validated_data.model_dump()
        )

        if state is not None:
            logger.info(
            "Hive state updated for %s",
            state.device_id,
        )

        if topic == topics.TELEMETRY_TOPIC:
            try:
                result = self.analyze_and_publish(state.device_id)  
                logger.info(
                    "Colony analysis completed for %s. Health Index: %s",
                    state.device_id,
                    result["assessment"]["healthIndex"],
                )
            except Exception:
                logger.exception(
                    "Failed to analyze and publish colony assessment for %s",
                    state.device_id,
                )

        return validated_data

    def get_hive_state(self, device_id):
        return self.state_service.get_state(device_id)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            logger.error("MQTT connection failed: %s", reason_code)
            return

        logger.info("Connected to MQTT Broker")

        client.subscribe(topics.TELEMETRY_TOPIC)
        client.subscribe(topics.SOUND_FEATURES_TOPIC)
        client.subscribe(topics.ACTUATORS_STATE_TOPIC)

    def _on_message(self, client, userdata, message):
        try:
            payload = message.payload.decode("utf-8")
            self.handle_message(message.topic, payload)

        except ValidationError as error:
            logger.error("MQTT payload validation failed: %s", error)

        except (UnicodeDecodeError, ValueError) as error:
            logger.error("Invalid MQTT message: %s", error)

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties
    ):
        logger.warning("Disconnected from MQTT Broker: %s", reason_code)

    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()

    def analyze_hive(self, device_id):
        return self.analysis_service.analyze_hive(device_id)

    def analyze_and_publish(self, device_id):
            
        result = self.analyze_hive(device_id)

        # Save colony assessment
        database.save_assessment(result["assessment"])

        # Save and publish generated alerts
        for alert in result["alerts"]:
            database.save_alert(alert)

            self.publish(
                topics.ALERTS_TOPIC,
                alert,
            )

        # Publish colony assessment
        self.publish(
            topics.PREDICTIONS_TOPIC,
            result["assessment"],
        )

        return result