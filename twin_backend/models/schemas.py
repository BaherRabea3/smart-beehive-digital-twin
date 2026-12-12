
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TelemetryPayload(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
    )

    device_id: str = Field(alias="deviceId", min_length=1)
    timestamp_utc: datetime = Field(alias="timestampUtc")
    temperature_c: float = Field(alias="temperatureC")
    humidity_pct: float = Field(alias="humidityPct")
    weight_kg: float = Field(alias="weightKg")
    sequence: int | None = None



class SoundFeaturesPayload(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
    )

    device_id: str = Field(alias="deviceId", min_length=1)
    timestamp_utc: datetime = Field(alias="timestampUtc")
    scenario: Literal["normal", "abnormal", "simulated_swarming"]
    dominant_frequency_hz: float = Field(alias="dominantFrequencyHz")
    spectral_energy: float = Field(alias="spectralEnergy", ge=0)
    sound_level: float | None = Field(
        default=None,
        alias="soundLevel",
        ge=0,
        le=120,
    )
    sound_status: Literal["NORMAL", "ABNORMAL"] = Field(alias="soundStatus")



class ActuatorsStatePayload(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
    )

    device_id: str = Field(alias="deviceId", min_length=1)
    timestamp_utc: datetime = Field(alias="timestampUtc")
    fan: Literal["ON", "OFF"]
    led: Literal["ON", "OFF"]
    last_command_id: str = Field(alias="lastCommandId", min_length=1)
