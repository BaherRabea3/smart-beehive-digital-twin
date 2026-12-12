from twin_backend.models.schemas import TelemetryPayload
from twin_backend.services.hive_state_service import HiveStateService
from twin_backend.services.analysis_service import AnalysisService


def test_analysis_service_combines_environment_and_weight_results():
    state_service = HiveStateService()

    readings = [
        {
            "deviceId": "hive-01",
            "timestampUtc": "2026-12-12T10:00:00Z",
            "temperatureC": 33.5,
            "humidityPct": 55.0,
            "weightKg": 25.0,
        },
        {
            "deviceId": "hive-01",
            "timestampUtc": "2026-12-12T10:15:00Z",
            "temperatureC": 34.0,
            "humidityPct": 57.0,
            "weightKg": 25.2,
        },
        {
            "deviceId": "hive-01",
            "timestampUtc": "2026-12-12T10:30:00Z",
            "temperatureC": 38.0,
            "humidityPct": 79.0,
            "weightKg": 26.5,
        },
    ]

    for reading in readings:
        payload = TelemetryPayload.model_validate(reading)
        state_service.update_telemetry(payload)

    analysis_service = AnalysisService(state_service)
    result = analysis_service.analyze_hive("hive-01")

    assert result["deviceId"] == "hive-01"
    assert result["environment"]["status"] == "WARNING"
    assert "HIGH_TEMPERATURE" in result["environment"]["riskFactors"]
    assert "HIGH_HUMIDITY" in result["environment"]["riskFactors"]
    assert result["weight"]["status"] == "NORMAL"
    assert result["weight"]["trend"] == "INCREASING"