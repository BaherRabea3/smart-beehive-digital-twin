"""Mocked tests for MQTT configuration, TLS, authentication and subscriptions.

No network connection is made. These tests do NOT prove real EMQX Cloud
connectivity; verify that manually (see README / PowerShell steps).
"""
import ssl
from pathlib import Path
from unittest.mock import MagicMock, patch

import paho.mqtt.client as mqtt
import pytest

from twin_backend.mqtt import topics
from twin_backend.mqtt.mqtt_client import MQTTClient, MQTTConfig

EMQX_ENV = {
    "MQTT_BROKER": "o61018e2.aka.eu-central-1.emqxsl.com",
    "MQTT_PORT": "8883",
    "MQTT_USERNAME": "beehive_client",
    "MQTT_PASSWORD": "dummy-test-password",
    "MQTT_CLIENT_ID": "smart-beehive-backend",
    "DEVICE_ID": "hive-01",
    "MQTT_USE_TLS": "true",
}


@pytest.fixture
def mock_paho():
    with patch("twin_backend.mqtt.mqtt_client.mqtt.Client") as client_cls:
        yield client_cls


def ok_reason():
    reason = MagicMock()
    reason.is_failure = False
    return reason


# ---------------------------------------------------------------- config
def test_config_defaults_to_local_mosquitto():
    cfg = MQTTConfig.from_env({})
    assert (cfg.broker_host, cfg.broker_port) == ("localhost", 1883)
    assert cfg.use_tls is False
    assert cfg.username is None and cfg.password is None
    assert cfg.client_id == "smart-beehive-backend"
    assert cfg.device_id == "hive-01"


def test_config_reads_emqx_settings_from_env():
    cfg = MQTTConfig.from_env(EMQX_ENV)
    assert cfg.broker_host == "o61018e2.aka.eu-central-1.emqxsl.com"
    assert cfg.broker_port == 8883
    assert cfg.use_tls is True
    assert cfg.username == "beehive_client"
    assert cfg.password == "dummy-test-password"


def test_config_blank_values_fall_back_to_defaults():
    cfg = MQTTConfig.from_env(
        {"MQTT_BROKER": "", "MQTT_PORT": "", "MQTT_USERNAME": "", "MQTT_PASSWORD": ""}
    )
    assert cfg.broker_host == "localhost" and cfg.broker_port == 1883


@pytest.mark.parametrize("value", ["true", "TRUE", "1", "yes", "on"])
def test_tls_flag_true_variants(value):
    assert MQTTConfig.from_env({"MQTT_USE_TLS": value}).use_tls is True


@pytest.mark.parametrize("value", ["false", "0", "no", "off", ""])
def test_tls_flag_false_variants(value):
    assert MQTTConfig.from_env({"MQTT_USE_TLS": value}).use_tls is False


@pytest.mark.parametrize(
    "env",
    [
        {"MQTT_USE_TLS": "maybe"},
        {"MQTT_PORT": "abc"},
        {"MQTT_PORT": "70000"},
        {"MQTT_USERNAME": "user"},       # username without password
        {"MQTT_PASSWORD": "secret"},     # password without username
    ],
)
def test_config_rejects_invalid_values(env):
    with pytest.raises(ValueError):
        MQTTConfig.from_env(env)


def test_password_never_appears_in_repr():
    assert "dummy-test-password" not in repr(MQTTConfig.from_env(EMQX_ENV))


# ------------------------------------------------------------ local mode
def test_local_mode_has_no_tls_and_no_auth(mock_paho):
    client = MQTTClient(config=MQTTConfig())
    paho = mock_paho.return_value
    paho.tls_set.assert_not_called()
    paho.username_pw_set.assert_not_called()
    assert (client.broker_host, client.broker_port) == ("localhost", 1883)


def test_legacy_constructor_arguments_still_work(mock_paho):
    client = MQTTClient("broker.local", 1884, config=MQTTConfig())
    assert (client.broker_host, client.broker_port) == ("broker.local", 1884)


# -------------------------------------------------------------- EMQX mode
def test_emqx_mode_enables_verified_tls_and_auth(mock_paho):
    MQTTClient(config=MQTTConfig.from_env(EMQX_ENV))
    paho = mock_paho.return_value

    kwargs = mock_paho.call_args.kwargs
    assert kwargs["client_id"] == "smart-beehive-backend"
    assert kwargs["protocol"] == mqtt.MQTTv311

    paho.username_pw_set.assert_called_once_with("beehive_client", "dummy-test-password")
    paho.tls_set.assert_called_once()
    tls_kwargs = paho.tls_set.call_args.kwargs
    assert tls_kwargs["cert_reqs"] == ssl.CERT_REQUIRED
    assert tls_kwargs["tls_version"] == ssl.PROTOCOL_TLS_CLIENT
    assert tls_kwargs["ca_certs"] is None  # system trust store
    paho.tls_insecure_set.assert_called_once_with(False)


def test_custom_ca_bundle_is_passed_through(mock_paho):
    env = {**EMQX_ENV, "MQTT_CA_CERT": "C:/certs/ca.pem"}
    MQTTClient(config=MQTTConfig.from_env(env))
    assert mock_paho.return_value.tls_set.call_args.kwargs["ca_certs"] == "C:/certs/ca.pem"


def test_tls_verification_is_never_disabled(mock_paho):
    MQTTClient(config=MQTTConfig.from_env(EMQX_ENV))
    paho = mock_paho.return_value
    assert paho.tls_insecure_set.call_args.args == (False,)
    assert paho.tls_set.call_args.kwargs["cert_reqs"] != ssl.CERT_NONE


def test_connect_uses_configured_host_port_and_starts_loop(mock_paho):
    client = MQTTClient(config=MQTTConfig.from_env(EMQX_ENV))
    client.connect()
    paho = mock_paho.return_value
    paho.connect_async.assert_called_once_with(
        "o61018e2.aka.eu-central-1.emqxsl.com", 8883, keepalive=60
    )
    paho.loop_start.assert_called_once()


def test_auto_reconnect_backoff_is_configured(mock_paho):
    MQTTClient(config=MQTTConfig())
    mock_paho.return_value.reconnect_delay_set.assert_called_once_with(
        min_delay=1, max_delay=60
    )


def test_graceful_shutdown_still_works(mock_paho):
    client = MQTTClient(config=MQTTConfig())
    client.disconnect()
    paho = mock_paho.return_value
    paho.loop_stop.assert_called_once()
    paho.disconnect.assert_called_once()


# ---------------------------------------------------------- subscriptions
EXPECTED_TOPICS = [
    topics.TELEMETRY_TOPIC,
    topics.SOUND_FEATURES_TOPIC,
    topics.ACTUATORS_STATE_TOPIC,
]


def test_topics_are_unchanged():
    assert topics.TELEMETRY_TOPIC == "beehive/hive-01/telemetry"
    assert topics.SOUND_FEATURES_TOPIC == "beehive/hive-01/sound/features"
    assert topics.ACTUATORS_STATE_TOPIC == "beehive/hive-01/actuators/state"
    assert topics.PREDICTIONS_TOPIC == "beehive/hive-01/twin/predictions"
    assert topics.ALERTS_TOPIC == "beehive/hive-01/alerts"
    assert topics.COMMANDS_TOPIC == "beehive/hive-01/commands"


def test_on_connect_subscribes_to_all_input_topics(mock_paho):
    client = MQTTClient(config=MQTTConfig())
    paho = MagicMock()
    client._on_connect(paho, None, {}, ok_reason(), None)
    assert [c.args[0] for c in paho.subscribe.call_args_list] == EXPECTED_TOPICS


def test_resubscribes_after_every_reconnect(mock_paho):
    client = MQTTClient(config=MQTTConfig())
    paho = MagicMock()
    client._on_connect(paho, None, {}, ok_reason(), None)   # first connect
    client._on_connect(paho, None, {}, ok_reason(), None)   # after reconnect
    subscribed = [c.args[0] for c in paho.subscribe.call_args_list]
    assert subscribed == EXPECTED_TOPICS * 2


def test_failed_connection_does_not_subscribe(mock_paho):
    client = MQTTClient(config=MQTTConfig())
    paho = MagicMock()
    failed = MagicMock()
    failed.is_failure = True
    client._on_connect(paho, None, {}, failed, None)
    paho.subscribe.assert_not_called()


def test_disconnect_callback_does_not_raise(mock_paho):
    client = MQTTClient(config=MQTTConfig())
    client._on_disconnect(MagicMock(), None, MagicMock(), MagicMock(), None)


# ---------------------------------------------------------- secret hygiene
def test_env_example_has_required_keys_and_no_secret():
    text = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8-sig")
    values = dict(
        line.split("=", 1) for line in text.splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    for key in ("MQTT_BROKER", "MQTT_PORT", "MQTT_USERNAME", "MQTT_PASSWORD",
                "MQTT_CLIENT_ID", "DEVICE_ID", "MQTT_USE_TLS"):
        assert key in values
    assert values["MQTT_PASSWORD"].strip() == ""


def test_source_contains_no_hardcoded_credentials():
    src = (Path(__file__).resolve().parents[1] / "twin_backend/mqtt/mqtt_client.py").read_text(encoding="utf-8")
    assert "beehive_client" not in src
    assert "CERT_NONE" not in src
    assert "tls_insecure_set(True)" not in src
