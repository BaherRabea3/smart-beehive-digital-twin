"""Builds the Twin Assessment payload (contract 5.3). Entry point for Member 3."""
from .common import latest_timestamp, utc_now
from .health_index import calculate_health_index
from .swarming_detection import assess_swarming_risk
from .alert_rules import generate_alerts


def assess_colony(sensor_findings, sound_findings, weight_findings=None,
                  device_id="hive-01", timestamp_utc=None) -> dict:
    """sensor_findings: M5 environment findings (may also include weight findings).
    weight_findings: M5 analyze_weight() output; defaults to sensor_findings.
    sound_findings: M4 sound payload (5.2) or finding(s).

    Returns {"assessment": <5.3 payload>, "alerts": [...], "details": {...}}.
    Publish `assessment` to beehive/hive-01/twin/predictions and each alert to
    beehive/hive-01/alerts.
    """
    weight_src = weight_findings if weight_findings is not None else sensor_findings
    sensor_all = [sensor_findings] if weight_findings is None else [sensor_findings, weight_findings]

    health = calculate_health_index(sensor_all, sound_findings)
    swarm = assess_swarming_risk(weight_src, sound_findings)

    ts = timestamp_utc or latest_timestamp(sensor_all, sound_findings) or utc_now()
    # Union of health factors and swarming factors (swarming ones are already a subset).
    factors = list(health["riskFactors"])
    summary = health["explanation"] if not factors else (
        f"{health['colonyStatus']}: " + "; ".join(health["riskFactors"]) +
        f". Swarming risk {swarm['swarmingRisk']} (experimental heuristic)."
    )
    assessment = {
        "deviceId": device_id,
        "timestampUtc": ts,
        "healthIndex": health["healthIndex"],
        "colonyStatus": health["colonyStatus"],
        "swarmingRisk": swarm["swarmingRisk"],
        "riskFactors": factors,
        "summary": summary if factors else "All indicators normal (simulated data, experimental score).",
    }
    alerts = generate_alerts([sensor_all, sound_findings], assessment)
    return {
        "assessment": assessment,
        "alerts": alerts,
        "details": {
            "componentScores": health["componentScores"],
            "healthExplanation": health["explanation"],
            "swarmingExplanation": swarm["explanation"],
            "ignoredFactors": health["ignoredFactors"],
        },
    }
