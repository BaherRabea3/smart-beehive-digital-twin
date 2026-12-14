"""Typed data models for the Member 7 Smart Beehive Digital Twin dashboard.

Field names in serialization helpers mirror the canonical JSON contracts
defined in ``Smart_Beehive_Digital_Twin_Team_Contract.docx`` and
``Smart_Beehive_Digital_Twin_Integration_Development_Guide.docx`` so that
mock fixtures and future M3 backend responses map cleanly without changing UI
components.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ColonyStatus = Literal["HEALTHY", "WARNING", "CRITICAL"]
SwarmingRisk = Literal["LOW", "MEDIUM", "HIGH"]
SoundScenario = Literal["normal", "abnormal", "simulated_swarming"]
SoundStatus = Literal["NORMAL", "ABNORMAL"]
AlertSeverity = Literal["WARNING", "CRITICAL"]
ActuatorStateValue = Literal["ON", "OFF"]
# Confirmed state may be UNKNOWN when the ESP32 has not reported any state yet.
ConfirmedActuatorValue = Literal["ON", "OFF", "UNKNOWN"]
DataMode = Literal["MOCK_SIMULATION", "BACKEND_LIVE"]
CommandStatus = Literal["PENDING_ESP32_CONFIRMATION"]

SYNTHETIC_AUDIO_LABEL = "Synthetic / Simulated Audio — Not Real Microphone Data"
SIMULATION_MODE_LABEL = "Simulation Mode — Mock Data"
EXPERIMENTAL_INDICATOR_DISCLAIMER = (
    "Health Index and Swarming Risk are experimental rule-based/heuristic "
    "indicators for simulation and demonstration only — not a scientific or "
    "biological diagnosis."
)
PENDING_CONFIRMATION_LABEL = "Pending ESP32 confirmation"


@dataclass(frozen=True)
class ScenarioDefinition:
    """Metadata describing a selectable dashboard simulation scenario."""

    key: str
    label: str
    short_description: str
    expected_outcome: str


@dataclass(frozen=True)
class TelemetryPoint:
    """Single environmental and weight reading (Contract Section 5.1)."""

    device_id: str
    timestamp_utc: str
    temperature_c: float
    humidity_pct: float
    weight_kg: float
    sequence: int | None = None

    def to_contract_dict(self) -> dict:
        return {
            "deviceId": self.device_id,
            "timestampUtc": self.timestamp_utc,
            "temperatureC": self.temperature_c,
            "humidityPct": self.humidity_pct,
            "weightKg": self.weight_kg,
            "sequence": self.sequence,
        }


@dataclass(frozen=True)
class SoundPlotData:
    """Plot-ready synthetic waveform and single-sided FFT spectrum arrays."""

    time_axis_s: list[float]
    waveform: list[float]
    frequencies_hz: list[float]
    magnitudes: list[float]
    sample_rate_hz: int = 4000
    duration_seconds: float = 2.0


@dataclass(frozen=True)
class SoundAnalysisData:
    """Synthetic acoustic features and plot series (Contract Section 5.2)."""

    device_id: str
    timestamp_utc: str
    scenario: SoundScenario
    dominant_frequency_hz: float
    spectral_energy: float
    sound_status: SoundStatus
    plot_data: SoundPlotData
    sound_level: float | None = None
    is_synthetic: bool = True
    synthetic_label: str = SYNTHETIC_AUDIO_LABEL
    normal_freq_min_hz: float = 180.0
    normal_freq_max_hz: float = 280.0

    def to_contract_dict(self) -> dict:
        payload: dict = {
            "deviceId": self.device_id,
            "timestampUtc": self.timestamp_utc,
            "scenario": self.scenario,
            "dominantFrequencyHz": self.dominant_frequency_hz,
            "spectralEnergy": self.spectral_energy,
            "soundStatus": self.sound_status,
        }
        if self.sound_level is not None:
            payload["soundLevel"] = self.sound_level
        return payload


@dataclass(frozen=True)
class AssessmentRecord:
    """Colony Health Index and Swarming Risk assessment (Contract Section 5.3)."""

    device_id: str
    timestamp_utc: str
    health_index: float
    colony_status: ColonyStatus
    swarming_risk: SwarmingRisk
    risk_factors: list[str]
    summary: str
    component_deductions: dict[str, float] = field(default_factory=dict)
    health_explanation: str = ""
    swarming_explanation: str = ""
    weight_trend: str = "STABLE"
    weight_change_kg: float = 0.0
    is_experimental: bool = True

    def to_contract_dict(self) -> dict:
        return {
            "deviceId": self.device_id,
            "timestampUtc": self.timestamp_utc,
            "healthIndex": self.health_index,
            "colonyStatus": self.colony_status,
            "swarmingRisk": self.swarming_risk,
            "riskFactors": list(self.risk_factors),
            "summary": self.summary,
        }


@dataclass(frozen=True)
class AlertRecord:
    """Structured colony alert (Contract Section 5 / M6 alert_rules)."""

    device_id: str
    timestamp_utc: str
    severity: AlertSeverity
    alert_type: str
    message: str
    risk_factors: list[str]

    def to_contract_dict(self) -> dict:
        return {
            "deviceId": self.device_id,
            "timestampUtc": self.timestamp_utc,
            "severity": self.severity,
            "alertType": self.alert_type,
            "message": self.message,
            "riskFactors": list(self.risk_factors),
        }


@dataclass(frozen=True)
class ActuatorStateRecord:
    """Confirmed actuator state reported by ESP32 (Contract Section 5.5)."""

    device_id: str
    timestamp_utc: str
    fan: ConfirmedActuatorValue
    led: ConfirmedActuatorValue
    last_command_id: str | None = None
    confirmed_by_esp32: bool = True

    def to_contract_dict(self) -> dict:
        return {
            "deviceId": self.device_id,
            "timestampUtc": self.timestamp_utc,
            "fan": self.fan,
            "led": self.led,
            "lastCommandId": self.last_command_id,
        }


@dataclass(frozen=True)
class ControlCommandReceipt:
    """Receipt returned when the UI submits a control request (Contract Section 5.4).

    A command receipt represents a *requested* command only. It must NEVER be
    displayed as the confirmed actuator state.
    """

    command_id: str
    device_id: str
    timestamp_utc: str
    requested_fan: ActuatorStateValue
    requested_led: ActuatorStateValue
    reason: str
    status: CommandStatus = "PENDING_ESP32_CONFIRMATION"
    status_message: str = PENDING_CONFIRMATION_LABEL
    is_mock: bool = True

    def to_command_dict(self) -> dict:
        return {
            "commandId": self.command_id,
            "timestampUtc": self.timestamp_utc,
            "fan": self.requested_fan,
            "led": self.requested_led,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class LatestHiveState:
    """Latest aggregated hive state returned by the data provider."""

    device_id: str
    latest_telemetry: TelemetryPoint
    latest_sound: SoundAnalysisData
    confirmed_actuator_state: ActuatorStateRecord
    last_updated_utc: str
    data_mode: DataMode = "MOCK_SIMULATION"


@dataclass(frozen=True)
class DashboardSnapshot:
    """Complete, internally consistent snapshot rendered by the dashboard UI."""

    device_id: str
    scenario: ScenarioDefinition
    data_mode: DataMode
    data_mode_label: str
    latest_state: LatestHiveState
    telemetry_history: list[TelemetryPoint]
    assessment: AssessmentRecord
    alerts: list[AlertRecord]
    sound_data: SoundAnalysisData
    confirmed_actuator_state: ActuatorStateRecord
