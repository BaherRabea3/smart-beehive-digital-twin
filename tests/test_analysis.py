from twin_backend.analysis.environment.temperature_analysis import analyze_temperature
from twin_backend.analysis.environment.humidity_analysis import analyze_humidity
from twin_backend.analysis.environment.weight_analysis import analyze_weight
from twin_backend.analysis.environment.environment_analysis import analyze_environment
from twin_backend.analysis.environment.mock_data import NORMAL_TELEMETRY, ABNORMAL_TELEMETRY


def test_normal_case():
    env = analyze_environment(NORMAL_TELEMETRY)
    w = analyze_weight(NORMAL_TELEMETRY)
    assert env["status"] == "NORMAL"
    assert env["riskFactors"] == []
    assert w["status"] == "NORMAL"
    assert w["riskFactors"] == []


def test_abnormal_case():
    t = analyze_temperature(ABNORMAL_TELEMETRY)
    h = analyze_humidity(ABNORMAL_TELEMETRY)
    w = analyze_weight(ABNORMAL_TELEMETRY)
    assert "HIGH_TEMPERATURE" in t["riskFactors"]
    assert "HIGH_HUMIDITY" in h["riskFactors"]
    assert "SUDDEN_WEIGHT_LOSS" in w["riskFactors"]
    assert w["observedChangeKg"] == -1.5


def test_gradual_weight_increase():
    readings = [
        {"deviceId": "hive-01", "timestampUtc": "2026-12-12T12:00:00Z", "weightKg": 24.0},
        {"deviceId": "hive-01", "timestampUtc": "2026-12-12T12:30:00Z", "weightKg": 24.3},
        {"deviceId": "hive-01", "timestampUtc": "2026-12-12T13:00:00Z", "weightKg": 24.8},
    ]
    res = analyze_weight(readings)
    assert res["event"] == "GRADUAL_WEIGHT_INCREASE"
    assert res["riskFactors"] == []