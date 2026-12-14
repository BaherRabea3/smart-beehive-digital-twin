"""Mocked tests for startup/reconnect resilience (no network is used).

These verify our use of paho's API, not real broker connectivity.
"""
from unittest.mock import MagicMock, patch

import pytest

from twin_backend.mqtt import topics
from twin_backend.mqtt.mqtt_client import MQTTClient, MQTTConfig

EXPECTED_TOPICS = [
    topics.TELEMETRY_TOPIC,
    topics.SOUND_FEATURES_TOPIC,
    topics.ACTUATORS_STATE_TOPIC,
]


@pytest.fixture
def mock_paho():
    with patch("twin_backend.mqtt.mqtt_client.mqtt.Client") as client_cls:
        yield client_cls.return_value


@pytest.fixture
def client(mock_paho):
    return MQTTClient(config=MQTTConfig())


def _ok():
    reason = MagicMock()
    reason.is_failure = False
    return reason


def test_connect_does_not_raise_when_broker_is_unavailable(client, mock_paho):
    # A blocking connect() would raise here; connect_async must be used instead.
    mock_paho.connect.side_effect = ConnectionRefusedError("broker down")
    client.connect()  # must not raise

    mock_paho.connect_async.assert_called_once_with("localhost", 1883, keepalive=60)
    mock_paho.connect.assert_not_called()
    mock_paho.loop_start.assert_called_once()


def test_connect_is_idempotent_single_network_loop(client, mock_paho):
    client.connect()
    client.connect()
    client.connect()
    mock_paho.connect_async.assert_called_once()
    mock_paho.loop_start.assert_called_once()


def test_connect_can_be_called_again_after_disconnect(client, mock_paho):
    client.connect()
    client.disconnect()
    client.connect()
    assert mock_paho.loop_start.call_count == 2
    mock_paho.loop_stop.assert_called_once()


def test_connect_fail_callback_is_registered_and_does_not_raise(client, mock_paho):
    assert mock_paho.on_connect_fail == client._on_connect_fail
    client._on_connect_fail(mock_paho, None)  # logs only


def test_reconnect_backoff_is_bounded(mock_paho):
    MQTTClient(config=MQTTConfig())
    mock_paho.reconnect_delay_set.assert_called_once_with(min_delay=1, max_delay=60)


def test_late_first_connection_subscribes_to_all_topics(client, mock_paho):
    client.connect()                       # broker down at startup (no CONNACK yet)
    mock_paho.subscribe.assert_not_called()

    client._on_connect(mock_paho, None, {}, _ok(), None)   # broker came up later
    assert [c.args[0] for c in mock_paho.subscribe.call_args_list] == EXPECTED_TOPICS


def test_resubscribes_after_each_reconnect(client, mock_paho):
    client.connect()
    for _ in range(3):  # initial connect + two reconnects after drops
        client._on_connect(mock_paho, None, {}, _ok(), None)
        client._on_disconnect(mock_paho, None, MagicMock(), MagicMock(), None)
    subscribed = [c.args[0] for c in mock_paho.subscribe.call_args_list]
    assert subscribed == EXPECTED_TOPICS * 3
    # No manual reconnect/extra loops: paho's single loop thread handles retries.
    mock_paho.reconnect.assert_not_called()
    mock_paho.loop_start.assert_called_once()


def test_failed_connack_does_not_subscribe_and_keeps_running(client, mock_paho):
    client.connect()
    failed = MagicMock()
    failed.is_failure = True
    client._on_connect(mock_paho, None, {}, failed, None)
    mock_paho.subscribe.assert_not_called()
    mock_paho.loop_stop.assert_not_called()


def test_disconnect_before_any_successful_connection(client, mock_paho):
    client.connect()
    client.disconnect()  # must not raise while still retrying
    mock_paho.loop_stop.assert_called_once()
    mock_paho.disconnect.assert_called_once()


def test_tls_and_auth_still_configured_with_async_connect(mock_paho):
    import ssl
    cfg = MQTTConfig(
        broker_host="host.example", broker_port=8883, username="u",
        password="p", use_tls=True,
    )
    MQTTClient(config=cfg).connect()
    mock_paho.username_pw_set.assert_called_once_with("u", "p")
    assert mock_paho.tls_set.call_args.kwargs["cert_reqs"] == ssl.CERT_REQUIRED
    mock_paho.tls_insecure_set.assert_called_once_with(False)
    mock_paho.connect_async.assert_called_once_with("host.example", 8883, keepalive=60)
