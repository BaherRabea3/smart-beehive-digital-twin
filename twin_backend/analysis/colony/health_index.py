"""Experimental rule-based Colony Health Index (0-100). Owner: Member 6.

healthIndex = clamp(100 - sum(weight of each active risk factor), 0, 100)
Weights/thresholds are team-chosen experimental demo values (see README.md).
"""
from .common import (
    HIGH_TEMPERATURE, LOW_TEMPERATURE, HIGH_HUMIDITY, LOW_HUMIDITY,
    SUDDEN_WEIGHT_LOSS, ABNORMAL_SOUND, collect_risk_factors,
)

# factor -> (component, points deducted)
WEIGHTS = {
    HIGH_TEMPERATURE: ("temperature", 15),
    LOW_TEMPERATURE: ("temperature", 12),
    HIGH_HUMIDITY: ("humidity", 12),
    LOW_HUMIDITY: ("humidity", 10),
    SUDDEN_WEIGHT_LOSS: ("weight", 30),
    ABNORMAL_SOUND: ("acoustic", 28),
}

# Status thresholds on the Health Index.
HEALTHY_MIN = 90   # >= 90 HEALTHY
WARNING_MIN = 60   # 60..89 WARNING, < 60 CRITICAL

COMPONENTS = ("temperature", "humidity", "weight", "acoustic")


def colony_status(health_index: float, healthy_min=HEALTHY_MIN, warning_min=WARNING_MIN) -> str:
    if health_index >= healthy_min:
        return "HEALTHY"
    if health_index >= warning_min:
        return "WARNING"
    return "CRITICAL"


def calculate_health_index(sensor_findings, sound_findings, weights=None,
                           healthy_min=HEALTHY_MIN, warning_min=WARNING_MIN) -> dict:
    """Combine M5 sensor/weight findings and M4 sound findings.

    Returns: healthIndex, colonyStatus, riskFactors, componentScores
    (points deducted per component), explanation.
    """
    table = weights or WEIGHTS
    all_factors = collect_risk_factors(sensor_findings, sound_findings)
    active = [f for f in all_factors if f in table]
    ignored = [f for f in all_factors if f not in table]

    component_scores = {c: 0 for c in COMPONENTS}
    for f in active:
        component, points = table[f]
        component_scores[component] += points

    index = float(max(0, min(100, 100 - sum(component_scores.values()))))
    status = colony_status(index, healthy_min, warning_min)

    if active:
        parts = ", ".join(f"{f} (-{table[f][1]})" for f in active)
        explanation = (f"Experimental Health Index {index:.0f}/100 -> {status}. "
                       f"Deductions: {parts}.")
    else:
        explanation = f"Experimental Health Index {index:.0f}/100 -> {status}. No risk factors detected."

    return {
        "healthIndex": index,
        "colonyStatus": status,
        "riskFactors": active,
        "componentScores": component_scores,
        "ignoredFactors": ignored,
        "explanation": explanation,
    }
