"""Data-provider abstraction and future M3 backend integration boundary.

Architecture rule (Integration Development Guide Section 8):
- UI components depend ONLY on ``DashboardDataProvider`` and typed models from
  ``dashboard.models``.
- While M3's complete dashboard read/control facade (including ``ControlService``)
  is not yet finalized, the UI runs on ``MockDashboardDataProvider``.
- ``BackendIntegrationAdapter`` defines the exact integration boundary for M3
  without inventing missing backend methods, modifying M3-owned files, or
  connecting directly to the ESP32 / MQTT broker.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from dashboard.mock_data import (
    DEFAULT_DEVICE_ID,
    DEFAULT_SCENARIO_KEY,
    SCENARIOS,
    build_mock_scenario_bundle,
    get_scenario_definition,
)
from dashboard.models import (
    ActuatorStateRecord,
    ActuatorStateValue,
    AlertRecord,
    AssessmentRecord,
    ControlCommandReceipt,
    DashboardSnapshot,
    DataMode,
    LatestHiveState,
    PENDING_CONFIRMATION_LABEL,
    SIMULATION_MODE_LABEL,
    ScenarioDefinition,
    SoundAnalysisData,
    TelemetryPoint,
)


class NoLiveDataError(RuntimeError):
    """Raised by a live provider when the backend has not produced the data yet."""


class DashboardDataProvider(ABC):
    """Abstract interface separating dashboard UI rendering from data sourcing."""

    @property
    def supports_control(self) -> bool:
        """Whether ``request_actuator_control`` is usable with this provider."""
        return True

    def _resolve_scenario(self, scenario: str) -> ScenarioDefinition:
        """Return the scenario metadata shown for this snapshot."""
        return get_scenario_definition(scenario)

    @property
    @abstractmethod
    def data_mode(self) -> DataMode:
        """Return whether the provider supplies mock or live backend data."""

    @property
    @abstractmethod
    def data_mode_label(self) -> str:
        """Return a user-facing banner label for the active data mode."""

    @abstractmethod
    def list_scenarios(self) -> list[ScenarioDefinition]:
        """Return all available simulation scenarios."""

    @abstractmethod
    def get_latest_hive_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> LatestHiveState:
        """Return the latest hive state (telemetry, sound, confirmed actuators)."""

    @abstractmethod
    def get_telemetry_history(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[TelemetryPoint]:
        """Return time-ordered telemetry readings for live monitoring charts."""

    @abstractmethod
    def get_latest_assessment(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> AssessmentRecord:
        """Return the latest experimental colony assessment."""

    @abstractmethod
    def get_alerts(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[AlertRecord]:
        """Return active structured alerts for the hive."""

    @abstractmethod
    def get_sound_data(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> SoundAnalysisData:
        """Return synthetic sound features plus waveform and FFT plot data."""

    @abstractmethod
    def get_confirmed_actuator_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> ActuatorStateRecord:
        """Return the last ESP32-confirmed actuator state."""

    @abstractmethod
    def request_actuator_control(
        self,
        device_id: str,
        fan: ActuatorStateValue,
        led: ActuatorStateValue,
        reason: str,
    ) -> ControlCommandReceipt:
        """Submit a control request without mutating confirmed actuator state."""

    def get_dashboard_snapshot(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> DashboardSnapshot:
        """Assemble a complete dashboard snapshot from the provider methods."""
        scenario_def = self._resolve_scenario(scenario)
        latest_state = self.get_latest_hive_state(device_id=device_id, scenario=scenario)
        telemetry_history = self.get_telemetry_history(device_id=device_id, scenario=scenario)
        assessment = self.get_latest_assessment(device_id=device_id, scenario=scenario)
        alerts = self.get_alerts(device_id=device_id, scenario=scenario)
        sound_data = self.get_sound_data(device_id=device_id, scenario=scenario)
        confirmed_actuators = self.get_confirmed_actuator_state(
            device_id=device_id,
            scenario=scenario,
        )
        return DashboardSnapshot(
            device_id=device_id,
            scenario=scenario_def,
            data_mode=self.data_mode,
            data_mode_label=self.data_mode_label,
            latest_state=latest_state,
            telemetry_history=telemetry_history,
            assessment=assessment,
            alerts=alerts,
            sound_data=sound_data,
            confirmed_actuator_state=confirmed_actuators,
        )


class MockDashboardDataProvider(DashboardDataProvider):
    """Self-contained mock data provider for M7 independent development and demos.

    All 7 required simulation scenarios are generated deterministically from
    ``dashboard.mock_data``. Control requests are handled strictly through mock
    callbacks that return a ``Pending ESP32 confirmation`` receipt and NEVER
    overwrite confirmed actuator state.
    """

    def __init__(self) -> None:
        self._command_counter: int = 0
        self._pending_commands: list[ControlCommandReceipt] = []

    @property
    def data_mode(self) -> DataMode:
        return "MOCK_SIMULATION"

    @property
    def data_mode_label(self) -> str:
        return SIMULATION_MODE_LABEL

    def list_scenarios(self) -> list[ScenarioDefinition]:
        return list(SCENARIOS)

    def _bundle(self, device_id: str, scenario: str) -> dict[str, Any]:
        return build_mock_scenario_bundle(scenario_key=scenario, device_id=device_id)

    def get_latest_hive_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> LatestHiveState:
        bundle = self._bundle(device_id, scenario)
        history: list[TelemetryPoint] = bundle["telemetry_history"]
        sound_data: SoundAnalysisData = bundle["sound_data"]
        actuators: ActuatorStateRecord = bundle["confirmed_actuator_state"]
        return LatestHiveState(
            device_id=device_id,
            latest_telemetry=history[-1],
            latest_sound=sound_data,
            confirmed_actuator_state=actuators,
            last_updated_utc=history[-1].timestamp_utc,
            data_mode=self.data_mode,
        )

    def get_telemetry_history(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[TelemetryPoint]:
        return list(self._bundle(device_id, scenario)["telemetry_history"])

    def get_latest_assessment(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> AssessmentRecord:
        return self._bundle(device_id, scenario)["assessment"]

    def get_alerts(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[AlertRecord]:
        return list(self._bundle(device_id, scenario)["alerts"])

    def get_sound_data(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> SoundAnalysisData:
        return self._bundle(device_id, scenario)["sound_data"]

    def get_confirmed_actuator_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> ActuatorStateRecord:
        return self._bundle(device_id, scenario)["confirmed_actuator_state"]

    def request_actuator_control(
        self,
        device_id: str,
        fan: ActuatorStateValue,
        led: ActuatorStateValue,
        reason: str,
    ) -> ControlCommandReceipt:
        """Simulate dispatching a control request via mock callback.

        IMPORTANT: Never mutates confirmed actuator state. Returns a pending
        receipt stating ``Pending ESP32 confirmation``.
        """
        if fan not in ("ON", "OFF"):
            raise ValueError(f"fan must be 'ON' or 'OFF', got {fan!r}.")
        if led not in ("ON", "OFF"):
            raise ValueError(f"led must be 'ON' or 'OFF', got {led!r}.")

        clean_reason = reason.strip() if reason and reason.strip() else "MANUAL_DASHBOARD_REQUEST"
        self._command_counter += 1
        timestamp_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        receipt = ControlCommandReceipt(
            command_id=f"cmd-mock-{self._command_counter:04d}",
            device_id=device_id,
            timestamp_utc=timestamp_utc,
            requested_fan=fan,
            requested_led=led,
            reason=clean_reason,
            status="PENDING_ESP32_CONFIRMATION",
            status_message=PENDING_CONFIRMATION_LABEL,
            is_mock=True,
        )
        self._pending_commands.insert(0, receipt)
        return receipt

    def get_pending_commands(self) -> list[ControlCommandReceipt]:
        """Return mock control requests submitted in this provider session."""
        return list(self._pending_commands)


class BackendIntegrationAdapter(DashboardDataProvider):
    """Future M3 backend adapter boundary (placeholder until M3 exposes agreed APIs).

    Expected M3 integration dependencies (Integration Development Guide Section 8):
    1. Latest hive state: M3 ``HiveStateService.get_state(device_id)``
    2. Telemetry history: M3 ``HiveStateService.get_telemetry_history(device_id)``
    3. Latest assessment & alerts: M3 ``AnalysisService`` / agreed backend read facade
    4. Sound features + plot data: M3/M4 sound feature & plot-data read interface
    5. Confirmed actuator state: M3 ``HiveState.actuators_state`` (from ESP32 topic)
    6. Control requests: M3 ``ControlService`` (not yet implemented in ``twin_backend/services/``)

    Per M7 ownership rules, this adapter does NOT implement M3 services, does NOT
    invent unagreed backend methods, and does NOT publish MQTT commands directly.
    """

    INTEGRATION_REQUIREMENTS: tuple[str, ...] = (
        "M3 read facade for latest HiveState, telemetry history, assessment, and alerts",
        "M3/M4 read interface exposing both canonical sound features and plotData arrays",
        "M3 ControlService for validating and publishing actuator commands via MQTT",
        "Confirmed actuator state populated from ESP32 on beehive/hive-01/actuators/state",
    )

    def __init__(
        self,
        state_service: Any | None = None,
        analysis_service: Any | None = None,
        control_service: Any | None = None,
        sound_read_service: Any | None = None,
    ) -> None:
        self._state_service = state_service
        self._analysis_service = analysis_service
        self._control_service = control_service
        self._sound_read_service = sound_read_service

    @property
    def supports_control(self) -> bool:
        return False

    @property
    def data_mode(self) -> DataMode:
        return "BACKEND_LIVE"

    @property
    def data_mode_label(self) -> str:
        return "Connected Mode — M3 Backend (Pending Integration)"

    def list_scenarios(self) -> list[ScenarioDefinition]:
        return list(SCENARIOS)

    def _raise_not_ready(self, capability: str) -> None:
        raise NotImplementedError(
            f"BackendIntegrationAdapter.{capability} is awaiting the agreed M3 "
            "backend read/control interface (including M3 ControlService and "
            "sound plot-data exposure). Use MockDashboardDataProvider until M3 "
            "integration is finalized."
        )

    def get_latest_hive_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> LatestHiveState:
        self._raise_not_ready("get_latest_hive_state")

    def get_telemetry_history(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[TelemetryPoint]:
        self._raise_not_ready("get_telemetry_history")

    def get_latest_assessment(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> AssessmentRecord:
        self._raise_not_ready("get_latest_assessment")

    def get_alerts(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[AlertRecord]:
        self._raise_not_ready("get_alerts")

    def get_sound_data(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> SoundAnalysisData:
        self._raise_not_ready("get_sound_data")

    def get_confirmed_actuator_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> ActuatorStateRecord:
        self._raise_not_ready("get_confirmed_actuator_state")

    def request_actuator_control(
        self,
        device_id: str,
        fan: ActuatorStateValue,
        led: ActuatorStateValue,
        reason: str,
    ) -> ControlCommandReceipt:
        self._raise_not_ready("request_actuator_control")
