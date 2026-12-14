"""Read-only live provider backed by the M8 SQLite storage (M7 integration).

The M3 backend process persists every validated message and every generated
assessment/alert through ``twin_backend.storage.database``. This provider reads
those tables through the *existing* read functions only:

    get_telemetry_history / get_sound_history / get_assessment_history /
    get_alert_history / get_actuator_history

Rules respected:
- The dashboard never connects to MQTT or the ESP32 and never publishes commands.
- ``request_actuator_control`` is NOT implemented (M3 ``ControlService`` does not
  exist yet), so no command can leave the dashboard in live mode.
- Confirmed actuator state comes only from stored ``actuators/state`` messages;
  when none was received it is reported as ``UNKNOWN``.

Known gaps in what SQLite stores (handled explicitly, nothing is invented):
- ``riskFactors`` of an assessment are not stored -> derived from the alerts that
  carry the same ``timestamp_utc`` as the assessment (alerts are generated from
  those factors with the same timestamp).
- Health-index component deductions / detailed explanations are not stored ->
  left empty; only the stored ``summary`` is shown.
- Waveform/FFT arrays (``plotData``) are not stored -> regenerated from the
  stored synthetic scenario with the M4 generator (fixed seed) and labelled.
"""

from __future__ import annotations

from functools import lru_cache

from dashboard.data_provider import DashboardDataProvider, NoLiveDataError
from dashboard.mock_data import DEFAULT_DEVICE_ID, DEFAULT_SCENARIO_KEY
from dashboard.models import (
    ActuatorStateRecord,
    ActuatorStateValue,
    AlertRecord,
    AssessmentRecord,
    ControlCommandReceipt,
    DataMode,
    LatestHiveState,
    ScenarioDefinition,
    SoundAnalysisData,
    SoundPlotData,
    TelemetryPoint,
)

LIVE_MODE_LABEL = "Live Mode — Read-Only (SQLite storage)"
PLOT_SEED = 42
_SWARMING_ALERT_TYPE = "POSSIBLE_SWARMING"
# The two factors M6 attaches to the POSSIBLE_SWARMING alert (alert_rules.py).
_SWARMING_FACTORS = ("SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND")
_ALLOWED_SCENARIOS = ("normal", "abnormal", "simulated_swarming")

LIVE_SCENARIO = ScenarioDefinition(
    key="live",
    label="Live Backend Data",
    short_description=(
        "Latest data persisted by the M3 backend (telemetry from the ESP32 "
        "simulation, synthetic sound features, assessments and alerts)."
    ),
    expected_outcome="Depends on what the running simulation currently publishes.",
)


@lru_cache(maxsize=8)
def _synthetic_plot_data(scenario: str) -> SoundPlotData:
    """Regenerate waveform + FFT arrays for a stored synthetic scenario."""
    if scenario not in _ALLOWED_SCENARIOS:
        return SoundPlotData([], [], [], [])

    # Imported lazily so mock mode never needs the analysis stack.
    from twin_backend.analysis.sound import analyze_scenario

    result = analyze_scenario(scenario, seed=PLOT_SEED)
    plot = result["features"]["plotData"]
    return SoundPlotData(
        time_axis_s=plot["timeAxis"],
        waveform=plot["waveform"],
        frequencies_hz=plot["frequenciesHz"],
        magnitudes=plot["magnitudes"],
        sample_rate_hz=int(result["audio"]["sampleRate"]),
        duration_seconds=float(result["audio"]["durationSeconds"]),
    )


class SQLiteReadOnlyProvider(DashboardDataProvider):
    """Dashboard data provider that only reads from the M8 SQLite database."""

    def __init__(self, history_limit: int = 100, alert_scan_limit: int = 50) -> None:
        if history_limit < 2:
            raise ValueError("history_limit must be >= 2.")
        self._history_limit = history_limit
        self._alert_scan_limit = alert_scan_limit

    # ------------------------------------------------------------------
    # Provider metadata
    # ------------------------------------------------------------------
    @property
    def supports_control(self) -> bool:
        return False

    @property
    def data_mode(self) -> DataMode:
        return "BACKEND_LIVE"

    @property
    def data_mode_label(self) -> str:
        return LIVE_MODE_LABEL

    def list_scenarios(self) -> list[ScenarioDefinition]:
        return []

    def _resolve_scenario(self, scenario: str) -> ScenarioDefinition:
        return LIVE_SCENARIO

    # ------------------------------------------------------------------
    # Row -> model helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _import_database():
        from twin_backend.storage import database

        return database

    def _telemetry_points(self, device_id: str) -> list[TelemetryPoint]:
        rows = self._import_database().get_telemetry_history(
            device_id, limit=self._history_limit
        )
        if not rows:
            raise NoLiveDataError(
                f"No telemetry stored yet for '{device_id}'. Start the backend "
                "and the ESP32 simulation, then refresh."
            )
        # Storage returns newest first; charts need oldest first.
        return [
            TelemetryPoint(
                device_id=row["device_id"],
                timestamp_utc=row["timestamp_utc"],
                temperature_c=float(row["temperature_c"]),
                humidity_pct=float(row["humidity_pct"]),
                weight_kg=float(row["weight_kg"]),
                sequence=row["sequence"],
            )
            for row in reversed(rows)
        ]

    # ------------------------------------------------------------------
    # DashboardDataProvider implementation
    # ------------------------------------------------------------------
    def get_telemetry_history(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[TelemetryPoint]:
        return self._telemetry_points(device_id)

    def get_sound_data(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> SoundAnalysisData:
        rows = self._import_database().get_sound_history(device_id, limit=1)
        if not rows:
            raise NoLiveDataError(
                f"No sound features stored yet for '{device_id}'. Publish "
                "synthetic sound features (SoundBridge) to "
                "beehive/hive-01/sound/features."
            )
        row = rows[0]
        scenario_name = row["scenario"] or "normal"
        return SoundAnalysisData(
            device_id=row["device_id"],
            timestamp_utc=row["timestamp_utc"],
            scenario=scenario_name,
            dominant_frequency_hz=float(row["dominant_frequency_hz"] or 0.0),
            spectral_energy=float(row["spectral_energy"] or 0.0),
            sound_status=row["sound_status"] or "NORMAL",
            sound_level=row["sound_level"],
            plot_data=_synthetic_plot_data(scenario_name),
        )

    def _latest_assessment_row(self, device_id: str) -> dict:
        rows = self._import_database().get_assessment_history(device_id, limit=1)
        if not rows:
            raise NoLiveDataError(
                f"No colony assessment stored yet for '{device_id}'. It is "
                "created after the first telemetry message is analysed."
            )
        return rows[0]

    def _alerts_for(self, device_id: str, timestamp_utc: str) -> list[dict]:
        """Alerts generated together with the assessment at ``timestamp_utc``."""
        rows = self._import_database().get_alert_history(
            device_id, limit=self._alert_scan_limit
        )
        return [row for row in rows if row["timestamp_utc"] == timestamp_utc]

    def get_latest_assessment(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> AssessmentRecord:
        # Reused M5 analysis for the weight trend shown on the Overview card.
        from twin_backend.analysis.environment.weight_analysis import analyze_weight

        row = self._latest_assessment_row(device_id)
        alerts = self._alerts_for(device_id, row["timestamp_utc"])
        risk_factors = [
            a["alert_type"] for a in alerts if a["alert_type"] != _SWARMING_ALERT_TYPE
        ]

        history = self._telemetry_points(device_id)
        weight = analyze_weight([p.to_contract_dict() for p in history])

        summary = row["summary"] or ""
        return AssessmentRecord(
            device_id=row["device_id"],
            timestamp_utc=row["timestamp_utc"],
            health_index=float(row["health_index"] or 0.0),
            colony_status=row["colony_status"],
            swarming_risk=row["swarming_risk"],
            risk_factors=risk_factors,
            summary=summary,
            component_deductions={},
            health_explanation=summary,
            swarming_explanation=(
                "Detailed swarming explanation is not persisted in SQLite; "
                "see the stored summary."
            ),
            weight_trend=weight["trend"],
            weight_change_kg=float(weight["observedChangeKg"]),
            is_experimental=True,
        )

    def get_alerts(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> list[AlertRecord]:
        try:
            row = self._latest_assessment_row(device_id)
        except NoLiveDataError:
            return []

        stored = self._alerts_for(device_id, row["timestamp_utc"])
        assessment_factors = [
            a["alert_type"] for a in stored if a["alert_type"] != _SWARMING_ALERT_TYPE
        ]
        records = []
        for alert in stored:
            if alert["alert_type"] == _SWARMING_ALERT_TYPE:
                factors = [f for f in _SWARMING_FACTORS if f in assessment_factors]
            else:
                factors = [alert["alert_type"]]
            records.append(
                AlertRecord(
                    device_id=alert["device_id"],
                    timestamp_utc=alert["timestamp_utc"],
                    severity=alert["severity"] or "WARNING",
                    alert_type=alert["alert_type"],
                    message=alert["message"] or "",
                    risk_factors=factors,
                )
            )
        # Storage order is newest-first by id; keep generation order.
        return list(reversed(records))

    def get_confirmed_actuator_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> ActuatorStateRecord:
        rows = self._import_database().get_actuator_history(device_id, limit=1)
        if not rows:
            # Never guess: no ESP32 confirmation received yet.
            return ActuatorStateRecord(
                device_id=device_id,
                timestamp_utc="Not received yet",
                fan="UNKNOWN",
                led="UNKNOWN",
                last_command_id=None,
                confirmed_by_esp32=False,
            )
        row = rows[0]
        return ActuatorStateRecord(
            device_id=row["device_id"],
            timestamp_utc=row["timestamp_utc"],
            fan=row["fan_state"],
            led=row["led_state"],
            last_command_id=row["command_id"],
            confirmed_by_esp32=True,
        )

    def get_latest_hive_state(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        scenario: str = DEFAULT_SCENARIO_KEY,
    ) -> LatestHiveState:
        history = self._telemetry_points(device_id)
        return LatestHiveState(
            device_id=device_id,
            latest_telemetry=history[-1],
            latest_sound=self.get_sound_data(device_id, scenario),
            confirmed_actuator_state=self.get_confirmed_actuator_state(
                device_id, scenario
            ),
            last_updated_utc=history[-1].timestamp_utc,
            data_mode=self.data_mode,
        )

    def request_actuator_control(
        self,
        device_id: str,
        fan: ActuatorStateValue,
        led: ActuatorStateValue,
        reason: str,
    ) -> ControlCommandReceipt:
        raise NotImplementedError(
            "Read-only mode: the dashboard cannot send actuator commands. "
            "This requires the M3 ControlService, which is not implemented yet."
        )
