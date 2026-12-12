"""Member 6 tests: normal, warning, critical, possible-swarming + contract checks."""
from twin_backend.analysis.colony import (
    calculate_health_index, assess_swarming_risk, generate_alerts, assess_colony,
)

TS = "2026-12-12T18:30:00Z"


def finding(*factors, status="WARNING", observed=None, threshold=None):
    return {"status": status, "riskFactors": list(factors), "message": "mock",
            "observedValue": observed, "threshold": threshold, "timestampUtc": TS}


NORMAL_SENSOR = [finding(status="OK")]
NORMAL_WEIGHT = finding(status="OK")
NORMAL_SOUND = {"deviceId": "hive-01", "timestampUtc": TS, "scenario": "normal",
                "dominantFrequencyHz": 220.0, "spectralEnergy": 0.75, "soundStatus": "NORMAL"}
ABNORMAL_SOUND = {**NORMAL_SOUND, "scenario": "abnormal", "dominantFrequencyHz": 520.0,
                  "spectralEnergy": 3.4, "soundStatus": "ABNORMAL"}


def test_normal():
    r = assess_colony(NORMAL_SENSOR, NORMAL_SOUND, NORMAL_WEIGHT)
    a = r["assessment"]
    assert a["healthIndex"] == 100.0 and a["colonyStatus"] == "HEALTHY"
    assert a["swarmingRisk"] == "LOW" and a["riskFactors"] == [] and r["alerts"] == []


def test_warning_abnormal_sound_matches_contract_example():
    r = assess_colony(NORMAL_SENSOR, ABNORMAL_SOUND, NORMAL_WEIGHT)
    a = r["assessment"]
    assert a["healthIndex"] == 72.0 and a["colonyStatus"] == "WARNING"
    assert a["swarmingRisk"] == "MEDIUM" and a["riskFactors"] == ["ABNORMAL_SOUND"]


def test_warning_high_temperature_with_threshold_detail():
    sensor = [finding("HIGH_TEMPERATURE", observed=36.0, threshold=33.0)]
    r = assess_colony(sensor, NORMAL_SOUND, NORMAL_WEIGHT)
    assert r["assessment"]["healthIndex"] == 85.0
    assert r["assessment"]["colonyStatus"] == "WARNING"
    assert "observed 36.0, threshold 33.0" in r["alerts"][0]["message"]


def test_critical():
    sensor = [finding("HIGH_TEMPERATURE", "HIGH_HUMIDITY")]
    weight = finding("SUDDEN_WEIGHT_LOSS", status="CRITICAL")
    r = assess_colony(sensor, ABNORMAL_SOUND, weight)
    a = r["assessment"]
    assert a["healthIndex"] == 15.0 and a["colonyStatus"] == "CRITICAL"
    assert any(x["severity"] == "CRITICAL" for x in r["alerts"])


def test_possible_swarming():
    weight = finding("SUDDEN_WEIGHT_LOSS", status="CRITICAL")
    s = assess_swarming_risk(weight, ABNORMAL_SOUND)
    assert s["swarmingRisk"] == "HIGH"
    assert set(s["riskFactors"]) == {"SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND"}
    r = assess_colony(NORMAL_SENSOR, ABNORMAL_SOUND, weight)
    types = [x["alertType"] for x in r["alerts"]]
    assert "POSSIBLE_SWARMING" in types and "SUDDEN_WEIGHT_LOSS" in types


def test_swarming_medium_and_low():
    assert assess_swarming_risk(finding("SUDDEN_WEIGHT_LOSS"), NORMAL_SOUND)["swarmingRisk"] == "MEDIUM"
    assert assess_swarming_risk(NORMAL_WEIGHT, ABNORMAL_SOUND)["swarmingRisk"] == "MEDIUM"
    assert assess_swarming_risk(NORMAL_WEIGHT, NORMAL_SOUND)["swarmingRisk"] == "LOW"


def test_honey_production_has_no_penalty():
    weight = finding("GRADUAL_WEIGHT_GAIN", status="INFO")
    r = assess_colony(NORMAL_SENSOR, NORMAL_SOUND, weight)
    assert r["assessment"]["healthIndex"] == 100.0
    assert "GRADUAL_WEIGHT_GAIN" in r["details"]["ignoredFactors"]


def test_accepts_dict_and_list_shapes():
    as_dict = {"temperature": finding("HIGH_TEMPERATURE"), "humidity": finding()}
    as_wrapped = {"findings": [finding("HIGH_TEMPERATURE")]}
    for src in (as_dict, as_wrapped, [finding("HIGH_TEMPERATURE")], finding("HIGH_TEMPERATURE")):
        assert calculate_health_index(src, NORMAL_SOUND)["healthIndex"] == 85.0


def test_score_clamped_and_custom_weights():
    sensor = [finding("HIGH_TEMPERATURE", "HIGH_HUMIDITY", "SUDDEN_WEIGHT_LOSS")]
    r = calculate_health_index(sensor, ABNORMAL_SOUND, weights={
        "HIGH_TEMPERATURE": ("temperature", 60), "HIGH_HUMIDITY": ("humidity", 60),
        "SUDDEN_WEIGHT_LOSS": ("weight", 60), "ABNORMAL_SOUND": ("acoustic", 60)})
    assert r["healthIndex"] == 0.0 and r["colonyStatus"] == "CRITICAL"


def test_contract_payload_fields_and_alert_keys():
    r = assess_colony(NORMAL_SENSOR, ABNORMAL_SOUND, finding("SUDDEN_WEIGHT_LOSS"))
    a = r["assessment"]
    assert set(a) == {"deviceId", "timestampUtc", "healthIndex", "colonyStatus",
                      "swarmingRisk", "riskFactors", "summary"}
    assert a["timestampUtc"].endswith("Z")
    assert a["colonyStatus"] in ("HEALTHY", "WARNING", "CRITICAL")
    for al in r["alerts"]:
        assert {"deviceId", "timestampUtc", "severity", "alertType", "message", "riskFactors"} <= set(al)
        assert al["severity"] in ("WARNING", "CRITICAL")


def test_generate_alerts_standalone():
    assessment = {"deviceId": "hive-01", "timestampUtc": TS,
                  "riskFactors": ["HIGH_HUMIDITY"], "swarmingRisk": "LOW"}
    alerts = generate_alerts([finding("HIGH_HUMIDITY", observed=85, threshold=75)], assessment)
    assert len(alerts) == 1 and alerts[0]["alertType"] == "HIGH_HUMIDITY"
