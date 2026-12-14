# Member 7 — Smart Beehive Digital Twin Dashboard

## Purpose
This module implements the **Member 7 (M7) Dashboard & Visualization** layer for the Smart Beehive Digital Twin using **Streamlit** and **Plotly**.

It runs independently in **Simulation Mode — Mock Data** first, while isolating all data reads and control actions behind a clean `DashboardDataProvider` interface so the UI can later connect to the existing Member 3 (`twin_backend/`) backend without rewriting UI components.

## Architecture
```text
dashboard/
├── dashboard.py                 # Main Streamlit entrypoint
├── models.py                    # Typed dataclasses aligned with canonical JSON contracts
├── data_provider.py             # DashboardDataProvider, MockDashboardDataProvider, BackendIntegrationAdapter
├── mock_data.py                 # Deterministic mock generator for all 7 simulation scenarios
├── requirements.txt             # M7-specific Python dependencies (Streamlit, Plotly, Pandas, NumPy)
├── README.md                    # Setup, run instructions, contract samples, limitations
└── components/
    ├── styles.py                # Theme-safe CSS cards, status badges, and Plotly layout helper
    ├── overview.py              # Section A: Overview KPI cards + experimental score breakdown
    ├── live_monitoring.py       # Section B: Plotly time-series charts (Temperature, Humidity, Weight)
    ├── sound_analysis.py        # Section C: Synthetic sound features, waveform, and FFT spectrum
    ├── alerts_panel.py          # Section D: Active alerts cards, severity filter, canonical table
    └── simulation_control.py    # Sections E & F: Scenario details, confirmed actuators, mock controls
```

### Key Architectural Boundaries
- **No duplicate backend:** Does not recreate M3 MQTT handling, M4/M5/M6 analysis services, or M8 storage.
- **No direct ESP32/MQTT access:** The dashboard never connects directly to the ESP32 or publishes raw MQTT commands.
- **Confirmed actuator state invariant:** Requested commands via mock callbacks display **`Pending ESP32 confirmation`** and **never** overwrite the displayed confirmed ESP32 actuator state.
- **Clear simulation/experimental labeling:**
  - Dashboard banner: `Simulation Mode — Mock Data`
  - Sound panel & plots: `Synthetic / Simulated Audio — Not Real Microphone Data`
  - Health Index & Swarming Risk: Explicitly labeled as experimental rule-based/heuristic indicators, not scientific or biological diagnosis.

## Dependencies
Core dependencies already listed in the root `requirements.txt` (`pandas`, `numpy`) plus M7 UI packages:
- `streamlit`
- `plotly`

Install dashboard dependencies:
```bash
pip install -r dashboard/requirements.txt
```

## How to Run
From the repository root:
```bash
streamlit run dashboard/dashboard.py
```

## Live Mode (Read-Only, SQLite)
Select **Data Source → Live (read-only, SQLite)** in the sidebar. `dashboard/sqlite_provider.py`
(`SQLiteReadOnlyProvider`) reads what the M3 backend persisted through the existing
`twin_backend.storage.database` read functions. Run the backend (which writes to
`smart_beehive.db`) in a separate process, then press **Refresh data**.

- The dashboard never connects to MQTT/ESP32 and cannot send commands (`ControlService` does not exist yet).
- Confirmed actuator state = latest stored `actuators/state` message, or `UNKNOWN` if none was received.
- Risk factors are derived from the alerts stored with the same timestamp as the assessment.
- Not persisted, so not shown in live mode: component deductions and detailed explanations.
- Waveform/FFT curves are regenerated from the stored synthetic scenario (fixed seed) and labelled as such.

## Supported Simulation Scenarios
1. **Normal** — Stable environmental/weight readings, normal synthetic sound (`220 Hz`), Health Index `100`, `HEALTHY`, Swarming Risk `LOW`, no alerts.
2. **High Temperature** — Temperature rises to `38.4 °C` (`>= 36.0 °C`), Health Index `85`, `WARNING`, `HIGH_TEMPERATURE` alert, confirmed Fan `ON`.
3. **High Humidity** — Humidity rises to `82.5 %` (`>= 75.0 %`), Health Index `88`, `WARNING`, `HIGH_HUMIDITY` alert.
4. **Honey Production / Gradual Weight Increase** — Steady `+1.65 kg` weight increase, Health Index `100`, `HEALTHY`, positive weight trend, no sudden-loss alert.
5. **Sudden Weight Loss** — Abrupt `-1.93 kg` drop (`>= 1.0 kg`), Health Index `70`, `WARNING`, Swarming Risk `MEDIUM`, `CRITICAL` `SUDDEN_WEIGHT_LOSS` alert.
6. **Abnormal Sound** — Synthetic `abnormal` profile (`360 Hz`, elevated spectral energy), Health Index `72`, `WARNING`, Swarming Risk `MEDIUM`, `ABNORMAL_SOUND` alert.
7. **Possible Swarming** — Combined sudden weight loss (`-2.10 kg`) and synthetic `simulated_swarming` acoustic profile (`480 Hz`), Health Index `42`, `CRITICAL`, Swarming Risk `HIGH`, `POSSIBLE_SWARMING` + component alerts.

## Sample Contract Data Shapes
All internal models map directly to the canonical Team Contract / Integration Guide JSON contracts:

### Sample Telemetry Input (`beehive/hive-01/telemetry`)
```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:30:00Z",
  "temperatureC": 34.2,
  "humidityPct": 58.5,
  "weightKg": 26.43,
  "sequence": 124
}
```

### Sample Synthetic Sound Payload (`beehive/hive-01/sound/features`)
```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:30:00Z",
  "scenario": "simulated_swarming",
  "dominantFrequencyHz": 480.0,
  "spectralEnergy": 0.1669,
  "soundLevel": 72.2,
  "soundStatus": "ABNORMAL"
}
```

### Sample Mock Control Receipt (UI Callback Output)
```json
{
  "commandId": "cmd-mock-0001",
  "timestampUtc": "2026-12-12T18:32:00Z",
  "fan": "ON",
  "led": "ON",
  "reason": "MANUAL_DASHBOARD_TEST"
}
```
Displayed status in UI: **`Pending ESP32 confirmation`** (confirmed actuator state remains unchanged).

## Future M3 Backend Integration
`BackendIntegrationAdapter` in `dashboard/data_provider.py` defines the exact integration seam for:
- Latest hive state & telemetry history (M3 `HiveStateService`)
- Latest assessment & alerts (M3 `AnalysisService` / read facade)
- Synthetic sound features & waveform/FFT `plotData` (M3/M4 read interface)
- Confirmed actuator state (M3 `HiveState.actuators_state` populated by ESP32)
- Control command requests via M3 `ControlService` (not yet implemented in `twin_backend/services/`)

## Known Limitations
- Currently operates strictly in **Simulation Mode — Mock Data** until M3 exposes the agreed dashboard read facade, sound plot-data interface, and `ControlService`.
- Daily report download hook awaits M8's report-generation service integration.
- All acoustic signals are synthetic NumPy-generated demo waveforms, not real microphone recordings.
- Health Index and Swarming Risk are experimental rule-based indicators, not validated biological or machine-learning diagnoses.
