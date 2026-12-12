from typing import Any, Dict, List, Optional

try:
    from .temperature_analysis import analyze_temperature, TemperatureThresholds
    from .humidity_analysis import analyze_humidity, HumidityThresholds
except ImportError:
    from temperature_analysis import analyze_temperature, TemperatureThresholds
    from humidity_analysis import analyze_humidity, HumidityThresholds


def analyze_environment(
    telemetry_history: Optional[List[Dict[str, Any]]],
    temp_thresholds: Optional[TemperatureThresholds] = None,
    humidity_thresholds: Optional[HumidityThresholds] = None,
) -> Dict[str, Any]:
    temp_res = analyze_temperature(telemetry_history, temp_thresholds)
    hum_res = analyze_humidity(telemetry_history, humidity_thresholds)

    risk_factors = temp_res["riskFactors"] + hum_res["riskFactors"]

    if temp_res["status"] == "WARNING" or hum_res["status"] == "WARNING":
        status = "WARNING"
    elif temp_res["status"] == "INSUFFICIENT_DATA" and hum_res["status"] == "INSUFFICIENT_DATA":
        status = "INSUFFICIENT_DATA"
    else:
        status = "NORMAL"

    return {
        "parameter": "environment",
        "deviceId": temp_res["deviceId"],
        "timestampUtc": temp_res["timestampUtc"] or hum_res["timestampUtc"],
        "status": status,
        "riskFactors": risk_factors,
        "temperature": temp_res,
        "humidity": hum_res,
        "message": f"{temp_res['message']} {hum_res['message']}".strip(),
    }