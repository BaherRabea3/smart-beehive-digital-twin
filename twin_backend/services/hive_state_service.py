from datetime import datetime, timezone

from twin_backend.models.hive_state import HiveState
from twin_backend.models.schemas import (
    TelemetryPayload,
    SoundFeaturesPayload,
    ActuatorsStatePayload,
)


class HiveStateService:
    def __init__(self):
        self.states: dict[str, HiveState] = {}

    def get_state(self, device_id: str) -> HiveState:
        if device_id not in self.states:
            self.states[device_id] = HiveState(device_id=device_id)

        return self.states[device_id]

    def update_telemetry(
        self,
        payload: TelemetryPayload,
    ) -> HiveState:
        state = self.get_state(payload.device_id)

        state.telemetry = payload
        state.telemetry_history.append(payload)
        state.last_updated_utc = datetime.now(timezone.utc)

        return state

    def update_sound_features(
        self,
        payload: SoundFeaturesPayload,
    ) -> HiveState:
        state = self.get_state(payload.device_id)

        state.sound_features = payload
        state.last_updated_utc = datetime.now(timezone.utc)

        return state

    def update_actuators_state(
        self,
        payload: ActuatorsStatePayload,
    ) -> HiveState:
        state = self.get_state(payload.device_id)

        state.actuators_state = payload
        state.last_updated_utc = datetime.now(timezone.utc)

        return state

    def get_telemetry_history(self, device_id: str) -> list[dict]:
        state = self.get_state(device_id)

        return [
            reading.model_dump(by_alias=True, mode="json")
            for reading in state.telemetry_history
        ]