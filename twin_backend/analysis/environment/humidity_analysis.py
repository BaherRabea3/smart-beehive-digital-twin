from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class HumidityThresholds:
    high_humidity_pct: float = 75.0
    low_humidity_pct: float = 35.0
    change_threshold_pct: float = 5.0


def _compute_humidity_trend(hums: List[float], change_threshold: float) -> str:
    if len(hums) < 2:
        return "INSUFFICIENT_DATA"
    delta = hums[-1] - hums[0]
    if delta >= change_threshold:
        return "RISING"
    if delta <= -change_threshold:
        return "FALLING"
    return "STABLE"


def analyze_humidity(
    telemetry_history: Optional[List[Dict[str, Any]]],
    thresholds: Optional[HumidityThresholds] = None,
) -> Dict[str, Any]:
    cfg = thresholds or HumidityThresholds()
    records = [
        r for r in (telemetry_history or [])
        if isinstance(r, dict) and r.get("humidityPct") is not None
    ]

    if not records:
        return {
            "parameter": "humidity",
            "deviceId": "hive-01",
            "timestampUtc": None,
            "status": "INSUFFICIENT_DATA",
            "trend": "INSUFFICIENT_DATA",
            "riskFactors": [],
            "observedValue": None,
            "avgValue": None,
            "threshold": None,
            "sampleCount": 0,
            "message": "No valid humidity readings available.",
            "thresholdsUsed": asdict(cfg),
        }

    hums = [float(r["humidityPct"]) for r in records]
    latest = hums[-1]
    avg_val = round(sum(hums) / len(hums), 2)
    trend = _compute_humidity_trend(hums, cfg.change_threshold_pct)

    risk_factors: List[str] = []
    threshold_hit: Optional[float] = None
    status = "NORMAL"
    message = f"Humidity ({latest}%) is within normal range."

    if latest >= cfg.high_humidity_pct:
        status = "WARNING"
        risk_factors.append("HIGH_HUMIDITY")
        threshold_hit = cfg.high_humidity_pct
        message = f"Humidity ({latest}%) is above threshold ({cfg.high_humidity_pct}%)."
    elif latest <= cfg.low_humidity_pct:
        status = "WARNING"
        risk_factors.append("LOW_HUMIDITY")
        threshold_hit = cfg.low_humidity_pct
        message = f"Humidity ({latest}%) is below threshold ({cfg.low_humidity_pct}%)."

    return {
        "parameter": "humidity",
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