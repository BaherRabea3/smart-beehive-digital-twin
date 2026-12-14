
import json
import logging
import os
import ssl
import threading
from dataclasses import dataclass, field, replace
from typing import Mapping, Optional

import paho.mqtt.client as mqtt
from dotenv import load_dotenv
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

# Load variables from a local .env file. Real environment variables win
# (override=False), so deployments can still inject settings directly.
load_dotenv()

_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off"}


def _parse_bool(value: Optional[str], name: str) -> bool:
    if value is None or value.strip() == "":
        return False
    normalized = value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise ValueError(f"{name} must be true/false, got {value!r}")


@dataclass(frozen=True)
class MQTTConfig:
    """Broker settings. Defaults target a local Mosquitto (no TLS, no auth)."""

    broker_host: str = "localhost"
    broker_port: int = 1883
    username: Optional[str] = None
    password: Optional[str] = field(default=None, repr=False)  # never printed
    client_id: str = "smart-beehive-backend"
    device_id: str = "hive-01"
    use_tls: bool = False
    ca_cert: Optional[str] = None  # optional custom CA bundle; default = system CAs

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "MQTTConfig":
        env = os.environ if env is None else env

        def get(name: str, default: Optional[str] = None) -> Optional[str]:
            value = env.get(name)
            if value is None or value.strip() == "":
                return default
            return value.strip()

        try:
            port = int(get("MQTT_PORT", "1883"))
        except ValueError as error:
            raise ValueError("MQTT_PORT must be an integer") from error
        if not 1 <= port <= 65535:
            raise ValueError("MQTT_PORT must be between 1 and 65535")

        username = get("MQTT_USERNAME")
        # Do not strip the password: it may legitimately contain spaces.
        password = env.get("MQTT_PASSWORD") or None
        if bool(username) != bool(password):
            raise ValueError(
                "MQTT_USERNAME and MQTT_PASSWORD must be set together"
            )

        return cls(
            broker_host=get("MQTT_BROKER", "localhost"),
            broker_port=port,
            username=username,
            password=password,
            client_id=get("MQTT_CLIENT_ID", "smart-beehive-backend"),
            device_id=get("DEVICE_ID", "hive-01"),
            use_tls=_parse_bool(env.get("MQTT_USE_TLS"), "MQTT_USE_TLS"),
            ca_cert=get("MQTT_CA_CERT"),
        )


class MQTTClient:
    def __init__(self, broker_host=None, broker_port=None, config=None):
        config = config or MQTTConfig.from_env()
        # Explicit arguments keep the old MQTTClient("host", port) usage working.
        if broker_host is not None:
            config = replace(config, broker_host=broker_host)
        if broker_port is not None:
            config = replace(config, broker_port=broker_port)
        self.config = config

        self.broker_host = config.broker_host
        self.broker_port = config.broker_port

        if config.device_id != topics.DEVICE_ID:
            logger.warning(
                "DEVICE_ID=%s differs from topics.DEVICE_ID=%s; MQTT topics "
                "are still built from topics.py",
                config.device_id,
                topics.DEVICE_ID,
            )

        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=config.client_id,
            protocol=mqtt.MQTTv311,
        )

        self._configure_security()
        # paho's network loop reconnects automatically; bound the backoff.
        self.client.reconnect_delay_set(min_delay=1, max_delay=60)

        # Guards against starting more than one network loop.
        self._loop_lock = threading.Lock()
        self._loop_started = False

        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        self.client.on_connect_fail = self._on_connect_fail

        self.state_service = HiveStateService()
        self.analysis_service = AnalysisService(self.state_service)

        self.schemas = {
            topics.TELEMETRY_TOPIC: TelemetryPayload,
            topics.SOUND_FEATURES_TOPIC: SoundFeaturesPayload,
            topics.ACTUATORS_STATE_TOPIC: ActuatorsStatePayload,
        }

        # Re-subscribed on every (re)connect because the session is clean.
        self.subscriptions = [
            topics.TELEMETRY_TOPIC,
            topics.SOUND_FEATURES_TOPIC,
            topics.ACTUATORS_STATE_TOPIC,
        ]

    def _configure_security(self):
        config = self.config

        if config.username:
            self.client.username_pw_set(config.username, config.password)

        if config.use_tls:
            # Full certificate-chain and hostname verification; never relaxed.
            self.client.tls_set(
                ca_certs=config.ca_cert,
                cert_reqs=ssl.CERT_REQUIRED,
                tls_version=ssl.PROTOCOL_TLS_CLIENT,
            )
            self.client.tls_insecure_set(False)

    def connect(self):
        logger.info(
            "Connecting to MQTT broker %s:%s (client_id=%s, tls=%s, auth=%s)",
            self.broker_host,
            self.broker_port,
            self.config.client_id,
            self.config.use_tls,
            bool(self.config.username),
        )
        with self._loop_lock:
            if self._loop_started:
                logger.debug("MQTT network loop already running; connect() ignored")
                return

            # connect_async() never raises on an unreachable broker. The single
            # loop thread started below performs the first connection attempt and
            # keeps retrying (bounded backoff) until it succeeds, then reconnects
            # automatically after any later disconnect.
            self.client.connect_async(
                self.broker_host,
                self.broker_port,
                keepalive=60,
            )
            self.client.loop_start()
            self._loop_started = True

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

        for topic in self.subscriptions:
            client.subscribe(topic)

    def _on_message(self, client, userdata, message):
        try:
            payload = message.payload.decode("utf-8")
            self.handle_message(message.topic, payload)

        except ValidationError as error:
            logger.error("MQTT payload validation failed: %s", error)

        except (UnicodeDecodeError, ValueError) as error:
            logger.error("Invalid MQTT message: %s", error)

    def _on_connect_fail(self, client, userdata):
        logger.warning(
            "Could not reach MQTT broker %s:%s; retrying with backoff",
            self.broker_host,
            self.broker_port,
        )

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties
    ):
        logger.warning("Disconnected from MQTT Broker: %s", reason_code)

    def disconnect(self):
        with self._loop_lock:
            self.client.loop_stop()
            self.client.disconnect()
            self._loop_started = False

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