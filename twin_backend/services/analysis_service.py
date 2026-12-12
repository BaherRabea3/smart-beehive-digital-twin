
from twin_backend.analysis.environment.environment_analysis import analyze_environment
from twin_backend.analysis.environment.weight_analysis import analyze_weight
from twin_backend.analysis.colony import assess_colony
from twin_backend.services.hive_state_service import HiveStateService


class AnalysisService:
    def __init__(self, state_service: HiveStateService):
        self.state_service = state_service

    def analyze_hive(self, device_id: str) -> dict:
        # Get telemetry history
        history = self.state_service.get_telemetry_history(device_id)

        # M5: Environmental and weight analysis
        environment_result = analyze_environment(history)
        weight_result = analyze_weight(history)

        # M4: Get the latest sound features
        hive_state = self.state_service.get_state(device_id)

        sound_features = None
        if hive_state.sound_features is not None:
            sound_features = hive_state.sound_features.model_dump(
                by_alias=True,
                mode="json"
            )

        # M6: Colony health, swarming risk, and alerts
        colony_result = assess_colony(
            sensor_findings=environment_result,
            sound_findings=sound_features,
            weight_findings=weight_result,
            device_id=device_id,
        )

        return {
            "deviceId": device_id,
            "environment": environment_result,
            "weight": weight_result,
            "assessment": colony_result["assessment"],
            "alerts": colony_result["alerts"],
            "details": colony_result["details"],
        }
