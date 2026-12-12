from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class TemperatureThresholds:
    high_temp_c: float = 36.0
    low_temp_c: float = 18.0
    change_threshold_c: float = 1.5


def _compute_temp_trend(temps: List[float], change_threshold: float) -> str:
    if len(temps) < 2:
        return "INSUFFICIENT_DATA"
    delta = temps[-1] - temps[0]
    if delta >= change_threshold:
        return "RISING"
    if delta <= -change_threshold:
        return "FALLING"
    return "STABLE"


def analyze_temperature(
    telemetry_history: Optional[List[Dict[str, Any]]],
    thresholds: Optional[TemperatureThresholds] = None,
) -> Dict[str, Any]:
    cfg = thresholds or TemperatureThresholds()
    records = [
        r for r in (telemetry_history or [])
        if isinstance(r, dict) and r.get("temperatureC") is not None
    ]

    if not records:
        return {
            "parameter": "temperature",
            "deviceId": "hive-01",
            "timestampUtc": None,
            "status": "INSUFFICIENT_DATA",
            "trend": "INSUFFICIENT_DATA",
            "riskFactors": [],
            "observedValue": None,
            "avgValue": None,
            "threshold": None,
            "sampleCount": 0,
            "message": "No valid temperature readings available.",
            "thresholdsUsed": asdict(cfg),
        }

    temps = [float(r["temperatureC"]) for r in records]
    latest = temps[-1]
    avg_val = round(sum(temps) / len(temps), 2)
    trend = _compute_temp_trend(temps, cfg.change_threshold_c)

    risk_factors: List[str] = []
    threshold_hit: Optional[float] = None
    status = "NORMAL"
    message = f"Temperature ({latest} C) is within normal range."

    if latest >= cfg.high_temp_c:
        status = "WARNING"
        risk_factors.append("HIGH_TEMPERATURE")
        threshold_hit = cfg.high_temp_c
        message = f"Temperature ({latest} C) is above threshold ({cfg.high_temp_c} C)."
    elif latest <= cfg.low_temp_c:
        status = "WARNING"
        risk_factors.append("LOW_TEMPERATURE")
        threshold_hit = cfg.low_temp_c
        message = f"Temperature ({latest} C) is below threshold ({cfg.low_temp_c} C)."

    return {
        "parameter": "temperature",
        "deviceId": str(records[-1].get("deviceId") or "hive-01"),
        "timestampUtc": records[-1].get("timestampUtc"),
        "status": status,
        "trend": trend,
        "riskFactors": risk_factors,
        "observedValue": latest,
        "avgValue": avg_val,
        "threshold": threshold_hit,
        "sampleCount": len(records),
        "message": message,
        "thresholdsUsed": asdict(cfg),
    }