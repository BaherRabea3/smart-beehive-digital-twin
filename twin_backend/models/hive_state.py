from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from twin_backend.models.schemas import (
    TelemetryPayload,
    SoundFeaturesPayload,
    ActuatorsStatePayload,
)


class HiveState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str

    telemetry: TelemetryPayload | None = None
    telemetry_history: list[TelemetryPayload] = Field(default_factory=list)

    sound_features: SoundFeaturesPayload | None = None
    actuators_state: ActuatorsStatePayload | None = None

    last_updated_utc: datetime | None = None