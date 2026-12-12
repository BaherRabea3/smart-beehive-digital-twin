from twin_backend.analysis.environment.environment_analysis import analyze_environment
from twin_backend.analysis.environment.weight_analysis import analyze_weight
from twin_backend.services.hive_state_service import HiveStateService


class AnalysisService:
    def __init__(self, state_service: HiveStateService):
        self.state_service = state_service

    def analyze_hive(self, device_id: str) -> dict:
        history = self.state_service.get_telemetry_history(device_id)

        environment_result = analyze_environment(history)
        weight_result = analyze_weight(history)

        return {
            "deviceId": device_id,
            "environment": environment_result,
            "weight": weight_result,
        }