import json
from twin_backend.analysis.environment.temperature_analysis import analyze_temperature
from twin_backend.analysis.environment.humidity_analysis import analyze_humidity
from twin_backend.analysis.environment.weight_analysis import analyze_weight
from twin_backend.analysis.environment.environment_analysis import analyze_environment

NORMAL_TELEMETRY = [
    {"deviceId": "hive-01", "timestampUtc": "2026-12-12T10:00:00Z", "temperatureC": 33.5, "humidityPct": 55.0, "weightKg": 25.0},
    {"deviceId": "hive-01", "timestampUtc": "2026-12-12T10:15:00Z", "temperatureC": 34.0, "humidityPct": 57.0, "weightKg": 25.2},
    {"deviceId": "hive-01", "timestampUtc": "2026-12-12T10:30:00Z", "temperatureC": 34.2, "humidityPct": 58.0, "weightKg": 25.6},
]

ABNORMAL_TELEMETRY = [
    {"deviceId": "hive-01", "timestampUtc": "2026-12-12T11:00:00Z", "temperatureC": 34.5, "humidityPct": 62.0, "weightKg": 28.0},
    {"deviceId": "hive-01", "timestampUtc": "2026-12-12T11:15:00Z", "temperatureC": 36.2, "humidityPct": 70.0, "weightKg": 28.2},
    {"deviceId": "hive-01", "timestampUtc": "2026-12-12T11:30:00Z", "temperatureC": 38.0, "humidityPct": 79.0, "weightKg": 26.5},
]

if __name__ == "__main__":
    print("=== SAMPLE INPUT (ABNORMAL) ===")
    print(json.dumps(ABNORMAL_TELEMETRY, indent=2))

    print("\n=== TEMPERATURE OUTPUT ===")
    print(json.dumps(analyze_temperature(ABNORMAL_TELEMETRY), indent=2))

    print("\n=== HUMIDITY OUTPUT ===")
    print(json.dumps(analyze_humidity(ABNORMAL_TELEMETRY), indent=2))

    print("\n=== WEIGHT OUTPUT ===")
    print(json.dumps(analyze_weight(ABNORMAL_TELEMETRY), indent=2))

    print("\n=== ENVIRONMENT OUTPUT ===")
    print(json.dumps(analyze_environment(ABNORMAL_TELEMETRY), indent=2))