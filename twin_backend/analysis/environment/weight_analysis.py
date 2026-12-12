from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class WeightThresholds:
    gradual_gain_min_kg: float = 0.5
    sudden_drop_min_kg: float = 1.0


def analyze_weight(
    weight_history: Optional[List[Dict[str, Any]]],
    thresholds: Optional[WeightThresholds] = None,
) -> Dict[str, Any]:
    cfg = thresholds or WeightThresholds()
    records = [
        r for r in (weight_history or [])
        if isinstance(r, dict) and r.get("weightKg") is not None
    ]

    if not records:
        return {
            "parameter": "weight",
            "deviceId": "hive-01",
            "timestampUtc": None,
            "status": "INSUFFICIENT_DATA",
            "trend": "INSUFFICIENT_DATA",
            "event": None,
            "riskFactors": [],
            "observedValue": None,
            "observedChangeKg": 0.0,
            "maxStepDropKg": 0.0,
            "threshold": None,
            "sampleCount": 0,
            "message": "No valid weight readings available.",
            "thresholdsUsed": asdict(cfg),
        }

    weights = [float(r["weightKg"]) for r in records]
    net_change = round(weights[-1] - weights[0], 3)
    step_drops = [
        round(weights[i - 1] - weights[i], 3)
        for i in range(1, len(weights))
        if (weights[i - 1] - weights[i]) > 0
    ]
    max_drop = max(step_drops) if step_drops else 0.0

    risk_factors: List[str] = []
    event: Optional[str] = None
    threshold_hit: Optional[float] = None

    if len(weights) < 2:
        status = "INSUFFICIENT_DATA"
        trend = "INSUFFICIENT_DATA"
        observed_val = weights[-1]
        message = "At least 2 weight readings are needed to evaluate trend or sudden loss."
    elif max_drop >= cfg.sudden_drop_min_kg:
        status = "WARNING"
        trend = "DECREASING"
        event = "SUDDEN_WEIGHT_LOSS"
        risk_factors.append("SUDDEN_WEIGHT_LOSS")
        observed_val = max_drop
        threshold_hit = cfg.sudden_drop_min_kg
        message = f"Sudden weight loss of {max_drop} kg detected (threshold: {cfg.sudden_drop_min_kg} kg)."
    elif net_change >= cfg.gradual_gain_min_kg:
        status = "NORMAL"
        trend = "INCREASING"
        event = "GRADUAL_WEIGHT_INCREASE"
        observed_val = weights[-1]
        threshold_hit = cfg.gradual_gain_min_kg
        message = f"Gradual weight increase of +{net_change} kg observed."
    else:
        status = "NORMAL"
        trend = "STABLE"
        observed_val = weights[-1]
        message = "Weight is within normal trend."

    return {
        "parameter": "weight",
        "deviceId": str(records[-1].get("deviceId") or "hive-01"),
        "timestampUtc": records[-1].get("timestampUtc"),
        "status": status,
        "trend": trend,
        "event": event,
        "riskFactors": risk_factors,
        "observedValue": observed_val,
        "observedChangeKg": net_change,
        "maxStepDropKg": max_drop,
        "threshold": threshold_hit,
        "sampleCount": len(records),
        "message": message,
        "thresholdsUsed": asdict(cfg),
    }