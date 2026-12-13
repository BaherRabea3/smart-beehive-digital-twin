"""Member 7 dashboard tests: scenarios, canonical contracts, and control safety."""

from __future__ import annotations

import ast
from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from dashboard.data_provider import BackendIntegrationAdapter, MockDashboardDataProvider
from dashboard.models import PENDING_CONFIRMATION_LABEL, SYNTHETIC_AUDIO_LABEL

EXPECTED_SCENARIOS = {
    "normal",
    "high_temperature",
    "high_humidity",
    "honey_production",
    "sudden_weight_loss",
    "abnormal_sound",
    "possible_swarming",
}


def test_all_seven_scenarios_exist_and_produce_valid_contracts() -> None:
    provider = MockDashboardDataProvider()
    scenarios = provider.list_scenarios()
    keys = {s.key for s in scenarios}
    assert keys == EXPECTED_SCENARIOS
    assert len(scenarios) == 7

    for scenario in scenarios:
        snap = provider.get_dashboard_snapshot("hive-01", scenario.key)
        assert snap.device_id == "hive-01"
        assert snap.data_mode == "MOCK_SIMULATION"
        assert "Simulation Mode" in snap.data_mode_label
        assert len(snap.telemetry_history) >= 10

        # Canonical Telemetry JSON contract (Section 5.1)
        for pt in snap.telemetry_history:
            payload = pt.to_contract_dict()
            assert set(payload) == {
                "deviceId",
                "timestampUtc",
                "temperatureC",
                "humidityPct",
                "weightKg",
                "sequence",
            }
            assert payload["timestampUtc"].endswith("Z")
            assert 0.0 <= payload["humidityPct"] <= 100.0

        # Canonical Synthetic Sound contract (Section 5.2)
        snd = snap.sound_data
        assert snd.is_synthetic is True
        assert snd.synthetic_label == SYNTHETIC_AUDIO_LABEL
        snd_payload = snd.to_contract_dict()
        assert {
            "deviceId",
            "timestampUtc",
            "scenario",
            "dominantFrequencyHz",
            "spectralEnergy",
            "soundStatus",
        } <= set(snd_payload)
        assert snd_payload["scenario"] in ("normal", "abnormal", "simulated_swarming")
        assert snd_payload["soundStatus"] in ("NORMAL", "ABNORMAL")
        assert snd_payload["spectralEnergy"] >= 0.0
        assert len(snd.plot_data.time_axis_s) == len(snd.plot_data.waveform) > 0
        assert len(snd.plot_data.frequencies_hz) == len(snd.plot_data.magnitudes) > 0

        # Canonical Assessment contract (Section 5.3)
        assess_payload = snap.assessment.to_contract_dict()
        assert set(assess_payload) == {
            "deviceId",
            "timestampUtc",
            "healthIndex",
            "colonyStatus",
            "swarmingRisk",
            "riskFactors",
            "summary",
        }
        assert 0.0 <= assess_payload["healthIndex"] <= 100.0
        assert assess_payload["colonyStatus"] in ("HEALTHY", "WARNING", "CRITICAL")
        assert assess_payload["swarmingRisk"] in ("LOW", "MEDIUM", "HIGH")
        assert snap.assessment.is_experimental is True

        # Canonical Alert keys
        for alert in snap.alerts:
            al = alert.to_contract_dict()
            assert set(al) == {
                "deviceId",
                "timestampUtc",
                "severity",
                "alertType",
                "message",
                "riskFactors",
            }
            assert al["severity"] in ("WARNING", "CRITICAL")
            assert al["timestampUtc"].endswith("Z")

        # Canonical Confirmed Actuator State contract (Section 5.5)
        act_payload = snap.confirmed_actuator_state.to_contract_dict()
        assert set(act_payload) == {
            "deviceId",
            "timestampUtc",
            "fan",
            "led",
            "lastCommandId",
        }
        assert act_payload["fan"] in ("ON", "OFF")
        assert act_payload["led"] in ("ON", "OFF")


def test_scenario_consistency_matches_project_rules() -> None:
    provider = MockDashboardDataProvider()

    normal = provider.get_dashboard_snapshot("hive-01", "normal")
    assert normal.assessment.colony_status == "HEALTHY"
    assert normal.assessment.swarming_risk == "LOW"
    assert normal.alerts == []
    assert normal.sound_data.sound_status == "NORMAL"

    high_temp = provider.get_dashboard_snapshot("hive-01", "high_temperature")
    assert high_temp.latest_state.latest_telemetry.temperature_c >= 36.0
    assert high_temp.assessment.colony_status == "WARNING"
    assert any(a.alert_type == "HIGH_TEMPERATURE" for a in high_temp.alerts)

    high_hum = provider.get_dashboard_snapshot("hive-01", "high_humidity")
    assert high_hum.latest_state.latest_telemetry.humidity_pct >= 75.0
    assert high_hum.assessment.colony_status == "WARNING"
    assert any(a.alert_type == "HIGH_HUMIDITY" for a in high_hum.alerts)

    honey = provider.get_dashboard_snapshot("hive-01", "honey_production")
    assert honey.assessment.colony_status == "HEALTHY"
    assert honey.assessment.weight_trend == "INCREASING"
    assert honey.assessment.weight_change_kg >= 0.5
    assert honey.alerts == []

    weight_loss = provider.get_dashboard_snapshot("hive-01", "sudden_weight_loss")
    assert weight_loss.assessment.swarming_risk == "MEDIUM"
    assert any(a.alert_type == "SUDDEN_WEIGHT_LOSS" for a in weight_loss.alerts)

    abn_sound = provider.get_dashboard_snapshot("hive-01", "abnormal_sound")
    assert abn_sound.sound_data.sound_status == "ABNORMAL"
    assert abn_sound.assessment.health_index == 72.0
    assert abn_sound.assessment.swarming_risk == "MEDIUM"
    assert any(a.alert_type == "ABNORMAL_SOUND" for a in abn_sound.alerts)

    swarming = provider.get_dashboard_snapshot("hive-01", "possible_swarming")
    assert swarming.assessment.colony_status == "CRITICAL"
    assert swarming.assessment.swarming_risk == "HIGH"
    assert swarming.sound_data.scenario == "simulated_swarming"
    alert_types = {a.alert_type for a in swarming.alerts}
    assert {"POSSIBLE_SWARMING", "SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND"} <= alert_types


def test_mock_control_never_mutates_confirmed_actuator_state() -> None:
    provider = MockDashboardDataProvider()
    before = provider.get_confirmed_actuator_state("hive-01", "normal")
    assert before.fan == "OFF" and before.led == "OFF"

    receipt = provider.request_actuator_control(
        device_id="hive-01",
        fan="ON",
        led="ON",
        reason="UI_TEST",
    )
    assert receipt.status == "PENDING_ESP32_CONFIRMATION"
    assert receipt.status_message == PENDING_CONFIRMATION_LABEL
    assert receipt.requested_fan == "ON"
    assert receipt.requested_led == "ON"
    assert receipt.is_mock is True

    after = provider.get_confirmed_actuator_state("hive-01", "normal")
    assert after == before
    assert after.fan == "OFF" and after.led == "OFF"


def test_backend_adapter_is_explicit_stub_until_m3_ready() -> None:
    adapter = BackendIntegrationAdapter()
    assert adapter.data_mode == "BACKEND_LIVE"
    assert len(adapter.INTEGRATION_REQUIREMENTS) >= 4
    try:
        adapter.get_latest_hive_state("hive-01")
    except NotImplementedError as exc:
        assert "ControlService" in str(exc) or "M3" in str(exc)
    else:
        raise AssertionError("Expected NotImplementedError from BackendIntegrationAdapter stub")


def test_dashboard_never_imports_mqtt_directly() -> None:
    dashboard_dir = _REPO_ROOT / "dashboard"
    for py_file in dashboard_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("paho"), f"Direct MQTT import in {py_file}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("paho"), f"Direct MQTT import in {py_file}"
                assert not node.module.startswith("twin_backend.mqtt"), (
                    f"Direct backend MQTT import in {py_file}"
                )


if __name__ == "__main__":
    tests = [
        test_all_seven_scenarios_exist_and_produce_valid_contracts,
        test_scenario_consistency_matches_project_rules,
        test_mock_control_never_mutates_confirmed_actuator_state,
        test_backend_adapter_is_explicit_stub_until_m3_ready,
        test_dashboard_never_imports_mqtt_directly,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print(f"All {len(tests)} M7 dashboard tests passed.")
