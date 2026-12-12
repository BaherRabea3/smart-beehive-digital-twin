"""Structured alert generation. Owner: Member 6."""
from .common import (
    HIGH_TEMPERATURE, LOW_TEMPERATURE, HIGH_HUMIDITY, LOW_HUMIDITY,
    SUDDEN_WEIGHT_LOSS, ABNORMAL_SOUND, collect_findings, utc_now,
)

# factor -> (severity, actionable message)
ALERT_RULES = {
    HIGH_TEMPERATURE: ("WARNING", "High temperature inside the hive. Check ventilation; the fan may be turned on."),
    LOW_TEMPERATURE: ("WARNING", "Low temperature inside the hive. Check insulation and brood warmth."),
    HIGH_HUMIDITY: ("WARNING", "High humidity inside the hive. Check ventilation to avoid moisture buildup."),
    LOW_HUMIDITY: ("WARNING", "Low humidity inside the hive. Monitor the colony."),
    SUDDEN_WEIGHT_LOSS: ("CRITICAL", "Sudden weight loss detected. Inspect the hive; possible swarming event."),
    ABNORMAL_SOUND: ("WARNING", "Abnormal synthetic sound features detected. Monitor the colony."),
}

SWARMING_ALERT_TYPE = "POSSIBLE_SWARMING"


def _detail(finding):
    if not finding:
        return ""
    obs, thr = finding.get("observedValue"), finding.get("threshold")
    if obs is not None and thr is not None:
        return f" (observed {obs}, threshold {thr})"
    return ""


def generate_alerts(findings, assessment) -> list:
    """One alert per active risk factor + a POSSIBLE_SWARMING alert when swarmingRisk is HIGH.

    Alert keys (match DB `alerts` table): deviceId, timestampUtc, severity,
    alertType, message, riskFactors.
    """
    ts = assessment.get("timestampUtc") or utc_now()
    device = assessment.get("deviceId", "hive-01")

    by_factor = {}
    for f in collect_findings(findings):
        for code in f.get("riskFactors", []):
            by_factor.setdefault(code, f)

    alerts = []
    for code in assessment.get("riskFactors", []):
        if code not in ALERT_RULES:
            continue
        severity, message = ALERT_RULES[code]
        alerts.append({
            "deviceId": device, "timestampUtc": ts, "severity": severity,
            "alertType": code, "message": message + _detail(by_factor.get(code)),
            "riskFactors": [code],
        })

    if assessment.get("swarmingRisk") == "HIGH":
        alerts.append({
            "deviceId": device, "timestampUtc": ts, "severity": "CRITICAL",
            "alertType": SWARMING_ALERT_TYPE,
            "message": "Possible swarming (experimental heuristic): inspect the hive.",
            "riskFactors": [SUDDEN_WEIGHT_LOSS, ABNORMAL_SOUND],
        })
    return alerts
