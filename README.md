# Smart Beehive Digital Twin

A **simulation-only** Digital Twin of a smart beehive. A simulated ESP32 circuit (Wokwi) is intended to publish environmental and weight telemetry over MQTT; a Python backend validates the data, maintains the hive state, merges it with **synthetic** acoustic features, runs rule-based analysis, and publishes an experimental colony assessment and alerts. A Streamlit dashboard visualizes the results.

> **Read this first: simulation and experimental status**
> - No physical beehive, sensors, or microphone are used. All data is simulated.
> - Acoustic data is **synthetic**: it is generated mathematically with NumPy. It is not a recording and not an INMP441 microphone reading.
> - The **Health Index** and **Swarming Risk** are *experimental rule-based indicators*. They are not machine-learning models and not validated scientific, biological, or medical diagnoses. All thresholds and weights are team-chosen demo values.

---

## Table of Contents

1. [Project Overview and Objectives](#1-project-overview-and-objectives)
2. [Key Features](#2-key-features)
3. [System Architecture](#3-system-architecture)
4. [Technologies Used](#4-technologies-used)
5. [Project Structure](#5-project-structure)
6. [System Workflow](#6-system-workflow)
7. [MQTT Topics and Payloads](#7-mqtt-topics-and-payloads)
8. [Database Tables](#8-database-tables)
9. [Installation and Setup (Windows / PowerShell)](#9-installation-and-setup-windows--powershell)
10. [Environment Variables](#10-environment-variables)
11. [Running the Backend, Dashboard, and Tests](#11-running-the-backend-dashboard-and-tests)
12. [Dashboard Features and Pages](#12-dashboard-features-and-pages)
13. [Testing](#13-testing)
14. [Limitations](#14-limitations)
15. [Future Improvements](#15-future-improvements)
16. [Team Contributions](#16-team-contributions)
17. [License](#17-license)

---

## 1. Project Overview and Objectives

Beekeepers monitor colony condition through hive weight, internal temperature, humidity, and acoustic activity. This project builds a software-and-circuit **simulation** of that monitoring chain and shows how a Digital Twin can receive data, evaluate it, and present the result.

**Objectives**

- Receive and validate telemetry, synthetic sound features, and actuator state over MQTT.
- Maintain a per-device hive state with reading history.
- Analyze temperature, humidity, and weight trends (including gradual weight gain and sudden weight loss).
- Generate and analyze synthetic acoustic signals with FFT (normal, abnormal, simulated swarming).
- Compute an experimental 0-100 Health Index, colony status, swarming-risk level, and structured alerts.
- Present the results in a Streamlit dashboard that clearly labels simulated and experimental data.
- Demonstrate (as the long-term goal) a bidirectional loop: telemetry to analysis to command to actuator state.

### Implementation status at a glance

| Area | Status in this repository |
| :--- | :--- |
| MQTT client, payload validation, in-memory hive state | Implemented and unit-tested |
| Sound generation, FFT analysis, sound bridge to MQTT | Implemented and unit-tested |
| Temperature / humidity / weight analysis | Implemented and unit-tested |
| Health Index, swarming heuristic, alert rules | Implemented and unit-tested |
| Automatic assessment and alert publishing on telemetry | Implemented and unit-tested (with mocked publish) |
| Streamlit dashboard | Implemented, runs on **mock data only** |
| Dashboard to backend live connection | **Not implemented** (stub adapter raises `NotImplementedError`) |
| Backend control service / command publishing | **Not implemented** (topic constant only) |
| SQLite persistence and daily reports | **Not implemented** in the analyzed code |
| ESP32 firmware and Wokwi circuit | **Not present** in the analyzed snapshot |

---

## 2. Key Features

**Implemented and covered by code in the repository**

- **MQTT backend** (`MQTTClient`): connects with Paho MQTT 2.x (callback API v2), subscribes to the telemetry, sound-features, and actuator-state topics, decodes UTF-8 JSON, validates it with Pydantic models, and logs (rather than crashes on) invalid payloads.
- **Hive state** (`HiveStateService`): per-device latest telemetry, latest sound features, latest confirmed actuator state, and the full telemetry history (in memory).
- **Environmental analysis**: high/low temperature and humidity findings with configurable thresholds and trend labels.
- **Weight analysis**: net weight change, gradual weight increase (honey-production pattern), and sudden weight loss detection.
- **Synthetic sound pipeline**: three scenarios (`normal`, `abnormal`, `simulated_swarming`), FFT feature extraction (dominant frequency, spectral energy, synthetic sound level), a status classifier, plot-ready waveform/spectrum data, and Matplotlib plots.
- **Colony assessment**: experimental Health Index (0-100), colony status (`HEALTHY` / `WARNING` / `CRITICAL`), swarming risk (`LOW` / `MEDIUM` / `HIGH`), risk factors, and structured alerts.
- **Automatic publishing**: each valid telemetry message triggers an analysis; the assessment is published to the predictions topic and every alert to the alerts topic.
- **Sound bridge** (`SoundBridge`): runs a synthetic sound scenario and publishes the canonical 7-field payload to the sound-features topic.
- **Streamlit dashboard** (mock-data mode): overview KPI cards, time-series charts, waveform and FFT charts, alerts panel, seven simulation scenarios, confirmed-actuator display, and a mock control panel that never overwrites confirmed actuator state.
- **Test suite**: pytest tests for schemas, state, MQTT handling, analysis, colony logic, sound analysis, sound bridge, and the dashboard.

**Planned, not implemented** (see [Future Improvements](#15-future-improvements))

- ESP32 firmware / Wokwi circuit delivery, SQLite storage, daily reports, backend `ControlService`, and live dashboard integration.

---

## 3. System Architecture

Solid arrows show data paths implemented in the Python code. Dashed arrows and dashed boxes show paths or components that are defined in the project contracts but are **not implemented or not present** in this repository.

```mermaid
flowchart LR
    subgraph DEV["Simulated device - not in repo snapshot"]
        ESP["ESP32 on Wokwi<br/>DHT22, HX711, LED, Relay"]
    end

    subgraph SOUND["Synthetic sound module"]
        GEN["audio_generator"]
        FFT["fft_analysis"]
        BRIDGE["SoundBridge"]
        GEN --> FFT --> BRIDGE
    end

    BROKER[("MQTT Broker")]

    subgraph BACKEND["twin_backend - Python"]
        MQ["MQTTClient<br/>decode + validate"]
        HS["HiveStateService<br/>in-memory state + history"]
        AS["AnalysisService"]
        ENV["Environment and weight analysis"]
        COL["Colony assessment<br/>Health Index, swarming, alerts"]
        MQ --> HS
        MQ -->|"on telemetry"| AS
        AS --> ENV
        AS --> COL
    end

    DASH["Streamlit Dashboard<br/>mock data today"]
    DB[("SQLite storage<br/>planned")]
    CTRL["ControlService<br/>planned"]

    ESP -->|"telemetry"| BROKER
    ESP -->|"actuators/state"| BROKER
    BRIDGE -->|"sound/features"| BROKER
    BROKER --> MQ
    MQ -->|"twin/predictions + alerts"| BROKER

    BROKER -.-> DASH
    HS -.-> DB
    DASH -.->|"control request"| CTRL
    CTRL -.->|"commands"| BROKER
    BROKER -.->|"commands"| ESP

    style DEV stroke-dasharray: 5 5
    style DB stroke-dasharray: 5 5
    style CTRL stroke-dasharray: 5 5
```

**Dashboard isolation:** the dashboard reads data only through the abstract `DashboardDataProvider`. Today it uses `MockDashboardDataProvider`. A `BackendIntegrationAdapter` marks the future integration boundary but every method raises `NotImplementedError`. A test asserts the dashboard never imports `paho` or `twin_backend.mqtt` directly.

---

## 4. Technologies Used

| Area | Technology | Where it is used |
| :--- | :--- | :--- |
| Language | Python 3.10+ (uses `X \| None` type syntax) | Whole project |
| Messaging | MQTT via `paho-mqtt` (2.x API: `CallbackAPIVersion.VERSION2`) | `twin_backend/mqtt/` |
| Validation | `pydantic` v2 (`model_validate`, `ConfigDict`) | `twin_backend/models/` |
| Numerics / DSP | `numpy`, `scipy` (`rfft`, Hann window) | `twin_backend/analysis/sound/` |
| Plots (static) | `matplotlib` (Agg backend) | `sound_plots.py`, `demo_sound.py` |
| Data handling | `pandas` | Dashboard tables and charts |
| Dashboard | `streamlit`, `plotly` | `dashboard/` |
| Testing | `pytest` | `tests/` |
| Planned (not implemented) | Wokwi + ESP32, Arduino C++, SQLite, ReportLab | Per project plan documents |

> Dependencies are listed without version pins in the root `requirements.txt`. The code requires Pydantic v2 and Paho MQTT 2.x.

---

## 5. Project Structure

Only files present in the analyzed snapshot are listed.

```text
smart-beehive-digital-twin/
├── twin_backend/
│   ├── mqtt/
│   │   ├── mqtt_client.py          # MQTTClient: connect, subscribe, publish, handle_message, analyze_and_publish
│   │   └── topics.py               # Canonical topic constants for hive-01
│   ├── models/
│   │   ├── schemas.py              # Pydantic payload models (telemetry, sound features, actuator state)
│   │   └── hive_state.py           # HiveState model
│   ├── services/
│   │   ├── hive_state_service.py   # In-memory per-device state and telemetry history
│   │   ├── analysis_service.py     # Orchestrates environment, weight, and colony analysis
│   │   └── sound_bridge.py         # Runs a sound scenario and publishes it to MQTT
│   └── analysis/
│       ├── sound/                  # Synthetic audio, FFT features, plots, demo, sample JSON
│       │   ├── audio_generator.py
│       │   ├── fft_analysis.py
│       │   ├── sound_plots.py
│       │   ├── demo_sound.py
│       │   └── samples/            # normal.json, abnormal.json, simulated_swarming.json
│       ├── environment/            # Temperature, humidity, weight analysis and mock fixtures
│       │   ├── temperature_analysis.py
│       │   ├── humidity_analysis.py
│       │   ├── weight_analysis.py
│       │   ├── environment_analysis.py
│       │   └── mock_data.py
│       └── colony/                 # Health Index, swarming heuristic, alerts, assessment
│           ├── common.py
│           ├── health_index.py
│           ├── swarming_detection.py
│           ├── alert_rules.py
│           ├── assessment.py
│           └── samples/sample_assessment.json
├── dashboard/
│   ├── dashboard.py                # Streamlit entry point
│   ├── models.py                   # Typed dataclasses aligned with the JSON contracts
│   ├── data_provider.py            # DashboardDataProvider, Mock provider, backend adapter stub
│   ├── mock_data.py                # Deterministic data for the 7 scenarios
│   ├── requirements.txt            # streamlit, plotly, pandas, numpy
│   ├── README.md                   # Dashboard-specific documentation
│   └── components/                 # overview, live_monitoring, sound_analysis, alerts_panel,
│                                   # simulation_control, styles
├── tests/                          # pytest suite (see Testing)
├── .env.example                    # Environment variable template (placeholders only)
├── .gitignore
└── requirements.txt
```

**Referenced by the team documents but not present in the analyzed snapshot:** `firmware/wokwi-esp32/`, `twin_backend/storage/`, `twin_backend/services/control_service.py`, `twin_backend/services/integration_service.py`, `reports/daily_report.py`, `docs/`, and a root `README.md` / `LICENSE`.

---

## 6. System Workflow

**Target flow:** ESP32 → MQTT → Backend → Analysis → Database → Dashboard.
**Today:** the segments marked ✅ exist in code; the Database and live-Dashboard segments do not.

1. ✅ **Telemetry in.** An ESP32 (simulated in Wokwi, *not included here*) is expected to publish JSON telemetry to `beehive/hive-01/telemetry`.
2. ✅ **Sound features in.** `SoundBridge.analyze_and_publish(scenario, seed)` generates synthetic audio, extracts FFT features, and publishes the canonical payload to `beehive/hive-01/sound/features`.
3. ✅ **Validate and route.** `MQTTClient.handle_message` decodes JSON, requires a JSON object, validates against the topic's Pydantic schema, and updates `HiveStateService`. Invalid or non-UTF-8 payloads are logged and dropped.
4. ✅ **Analyze on telemetry.** Each valid telemetry message triggers `analyze_and_publish`:
   - `analyze_environment` and `analyze_weight` run on the full telemetry history.
   - The latest sound features (if any) are passed to `assess_colony` together with those findings.
   - `assess_colony` returns the assessment, alerts, and explanatory details.
5. ✅ **Publish results.** The assessment goes to `beehive/hive-01/twin/predictions`; each alert goes to `beehive/hive-01/alerts`.
6. ✅ **Actuator state in.** Confirmed fan/LED state from `beehive/hive-01/actuators/state` is validated and stored as the latest actuator state.
7. ❌ **Persistence.** Storing records in SQLite is *not implemented*.
8. ⚠️ **Dashboard.** Runs on mock data. Live connection to the backend is *not implemented*.
9. ❌ **Command feedback loop.** Backend command publishing and ESP32 confirmation handling are *not implemented* (the `commands` topic constant exists only).

```mermaid
sequenceDiagram
    participant ESP as ESP32 (Wokwi, external)
    participant SB as SoundBridge
    participant B as MQTT Broker
    participant MC as MQTTClient
    participant HS as HiveStateService
    participant AS as AnalysisService

    SB->>B: publish sound/features
    B->>MC: sound/features
    MC->>HS: update_sound_features
    ESP->>B: publish telemetry
    B->>MC: telemetry
    MC->>HS: update_telemetry (append to history)
    MC->>AS: analyze_hive(deviceId)
    AS->>HS: read history + latest sound
    AS-->>MC: assessment + alerts
    MC->>B: publish twin/predictions
    MC->>B: publish alerts (one message per alert)
    ESP->>B: publish actuators/state
    B->>MC: actuators/state
    MC->>HS: update_actuators_state
```

---

## 7. MQTT Topics and Payloads

Topic names are defined in `twin_backend/mqtt/topics.py` for the default device ID `hive-01`. Payloads are UTF-8 JSON. Timestamps are ISO 8601 UTC ending in `Z`.

| Topic | Direction | Handled in code |
| :--- | :--- | :--- |
| `beehive/hive-01/telemetry` | ESP32 → Backend | Subscribed, validated (`TelemetryPayload`), stored, triggers analysis |
| `beehive/hive-01/sound/features` | Sound module → Backend | Subscribed, validated (`SoundFeaturesPayload`), stored; published by `SoundBridge` |
| `beehive/hive-01/actuators/state` | ESP32 → Backend | Subscribed, validated (`ActuatorsStatePayload`), stored |
| `beehive/hive-01/twin/predictions` | Backend → Dashboard | Published by `analyze_and_publish` |
| `beehive/hive-01/alerts` | Backend → Dashboard | Published by `analyze_and_publish` (one message per alert) |
| `beehive/hive-01/commands` | Backend → ESP32 | **Constant defined only. Nothing publishes to it.** |

Publishing uses Paho's default QoS (0). QoS 1 for commands is recommended by the contract but not applicable yet.

### Telemetry (`TelemetryPayload`)

```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:30:00Z",
  "temperatureC": 34.2,
  "humidityPct": 62.5,
  "weightKg": 28.4,
  "sequence": 105
}
```

`sequence` is optional. Unknown fields are rejected (`extra="forbid"`).

### Synthetic sound features (`SoundFeaturesPayload`)

```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:30:02Z",
  "scenario": "normal",
  "dominantFrequencyHz": 220.0,
  "spectralEnergy": 0.01479,
  "soundLevel": 61.7,
  "soundStatus": "NORMAL"
}
```

`scenario` ∈ `normal | abnormal | simulated_swarming`; `soundStatus` ∈ `NORMAL | ABNORMAL`; `spectralEnergy ≥ 0`; `soundLevel` is optional and must be within 0-120. `soundLevel` is a synthetic dB-like index, not calibrated SPL.

### Actuator state (`ActuatorsStatePayload`)

```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:32:01Z",
  "fan": "ON",
  "led": "OFF",
  "lastCommandId": "cmd-0001"
}
```

`fan` and `led` ∈ `ON | OFF`. In the current schema `lastCommandId` is a required non-empty string.

### Colony assessment (published to `twin/predictions`)

```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:31:00Z",
  "healthIndex": 27.0,
  "colonyStatus": "CRITICAL",
  "swarmingRisk": "HIGH",
  "riskFactors": ["HIGH_TEMPERATURE", "SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND"],
  "summary": "CRITICAL: HIGH_TEMPERATURE; SUDDEN_WEIGHT_LOSS; ABNORMAL_SOUND. Swarming risk HIGH (experimental heuristic)."
}
```

(Taken from `twin_backend/analysis/colony/samples/sample_assessment.json`.)

### Alert (published to `alerts`)

```json
{
  "deviceId": "hive-01",
  "timestampUtc": "2026-12-12T18:31:00Z",
  "severity": "CRITICAL",
  "alertType": "SUDDEN_WEIGHT_LOSS",
  "message": "Sudden weight loss detected. Inspect the hive; possible swarming event. (observed -1.8, threshold -1.0)",
  "riskFactors": ["SUDDEN_WEIGHT_LOSS"]
}
```

Alert types produced by the code: `HIGH_TEMPERATURE`, `LOW_TEMPERATURE`, `HIGH_HUMIDITY`, `LOW_HUMIDITY`, `SUDDEN_WEIGHT_LOSS`, `ABNORMAL_SOUND`, and `POSSIBLE_SWARMING` (when swarming risk is `HIGH`). Severity is `WARNING` or `CRITICAL`.

### Command (contract definition only, not published by this backend)

```json
{
  "commandId": "cmd-0001",
  "timestampUtc": "2026-12-12T18:32:00Z",
  "fan": "ON",
  "led": "ON",
  "reason": "HIGH_TEMPERATURE"
}
```

---

## 8. Database Tables

> **Status: not implemented.** No SQLite module (`twin_backend/storage/`) is present in the analyzed code, and hive state is held **in memory only**. It is lost when the process stops.

The team contract specifies the following schema for the planned persistence layer (owner: M8). It is listed here as the design target, not as existing functionality.

| Planned table | Purpose | Minimum columns |
| :--- | :--- | :--- |
| `telemetry_readings` | Append-only history of sensor readings | `id`, `device_id`, `timestamp_utc`, `temperature_c`, `humidity_pct`, `weight_kg`, `sequence` |
| `sound_features` | Synthetic FFT feature records | `id`, `device_id`, `timestamp_utc`, `scenario`, `dominant_frequency_hz`, `spectral_energy`, `sound_level`, `sound_status` |
| `health_assessments` | Health Index / status / swarming-risk results | `id`, `device_id`, `timestamp_utc`, `health_index`, `colony_status`, `swarming_risk`, `summary` |
| `alerts` | Structured warning and critical alerts | `id`, `device_id`, `timestamp_utc`, `severity`, `alert_type`, `message`, `acknowledged` |
| `actuator_states` | Confirmed fan/LED states reported by the ESP32 | `id`, `device_id`, `timestamp_utc`, `fan_state`, `led_state`, `command_id` |

Planned rules: UTC timestamps, append-only records, parameterized SQL. The Daily Colony Health Summary report is likewise **not implemented**.

---

## 9. Installation and Setup (Windows / PowerShell)

**Prerequisites**

- Python **3.10 or newer** (required by the type-hint syntax used in the code)
- Git
- An MQTT broker, **only** if you want to run the live backend (e.g., a local Mosquitto install or a public broker). The tests and the dashboard do not need one.

```powershell
# 1. Clone the repository (replace the URL with your repository's URL)
git clone <repository-url>
cd smart-beehive-digital-twin

# 2. Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1
# If activation is blocked by execution policy, for this session only:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# 3. Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r dashboard/requirements.txt

# 4. (Optional) create a local environment file from the template
Copy-Item .env.example .env
```

> The root `requirements.txt` does **not** include `streamlit` or `plotly`. They are installed through `dashboard/requirements.txt`, so run both install commands.

---

## 10. Environment Variables

The repository ships a `.env.example` with placeholders only. `.env` is listed in `.gitignore` and must never be committed.

```dotenv
MQTT_BROKER=localhost
MQTT_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=
MQTT_CLIENT_ID=smart-beehive-backend
DEVICE_ID=hive-01
```

| Variable | Purpose | Safe default |
| :--- | :--- | :--- |
| `MQTT_BROKER` | Broker host name | `localhost` |
| `MQTT_PORT` | Broker port | `1883` |
| `MQTT_USERNAME` | Broker username, if required | *(empty)* |
| `MQTT_PASSWORD` | Broker password, if required | *(empty, never commit a real value)* |
| `MQTT_CLIENT_ID` | MQTT client identifier | `smart-beehive-backend` |
| `DEVICE_ID` | Hive device identifier | `hive-01` |

> **Important:** in the analyzed code, **nothing reads these variables yet**. `MQTTClient` takes `broker_host` / `broker_port` constructor arguments (defaults `localhost` / `1883`), uses a hard-coded client ID, and has no username/password or TLS support. `topics.py` hard-codes `DEVICE_ID = "hive-01"`. The template documents the intended configuration.

---

## 11. Running the Backend, Dashboard, and Tests

Run all commands from the repository root with the virtual environment active.

### Tests

```powershell
pytest
# or a single file:
pytest tests/test_colony.py
```

No broker, microphone, or Wokwi instance is required.

### Dashboard (mock data)

```powershell
streamlit run dashboard/dashboard.py
```

Streamlit opens the app in your browser (by default at `http://localhost:8501`).

### Synthetic sound demo

```powershell
python -m twin_backend.analysis.sound.demo_sound
```

Analyzes the three scenarios with seed `42`, writes the canonical JSON payloads to `twin_backend/analysis/sound/samples/` and PNG plots to `samples/plots/`, and prints a summary table. This overwrites the sample JSON files and generates plots.

### Environment / weight analysis demo

```powershell
python -m twin_backend.analysis.environment.mock_data
```

Prints sample temperature, humidity, weight, and environment findings for abnormal mock telemetry.

### Backend (MQTT) usage

**No runnable backend entry point** (such as a `main.py` or `__main__` module) exists in the analyzed code, so there is no single "start the backend" command. The classes can be used programmatically. The snippet below is an **illustrative example built from the existing API**, not a script shipped with the repository:

```python
import time
from twin_backend.mqtt.mqtt_client import MQTTClient
from twin_backend.services.sound_bridge import SoundBridge

client = MQTTClient(broker_host="localhost", broker_port=1883)
client.connect()                      # starts Paho's background network loop;
                                      # subscriptions are made in the on_connect callback

# Optionally publish one synthetic sound scenario to the broker
SoundBridge(client).analyze_and_publish("abnormal", seed=42)

while True:                           # keep the process alive
    time.sleep(1)
```

Any telemetry that arrives on `beehive/hive-01/telemetry` then triggers analysis, and results are published automatically to the predictions and alerts topics.

---

## 12. Dashboard Features and Pages

The dashboard (`dashboard/dashboard.py`) always runs in **Simulation Mode - Mock Data**. It is a single Streamlit page with an always-visible Overview and four sections, shown as tabs ("Tabbed View") or stacked vertically ("Full Page View").

**Sidebar:** scenario selector (7 scenarios), layout toggle, and a contract-info panel (device ID, active provider, synthetic-audio and confirmed-actuator notes).

| Section | What it shows |
| :--- | :--- |
| **Overview** | KPI cards for temperature, humidity, weight, Health Index, colony status, and swarming risk; an "Experimental Indicator" notice; an expandable score breakdown with per-component penalties and active risk factors. |
| **Live Monitoring** | Plotly time-series for temperature and humidity (with demo threshold lines) and weight (with sudden-drop annotation); an expandable table of telemetry history. |
| **Sound Analysis (Synthetic)** | Banner stating the audio is synthetic; sound status, dominant frequency, spectral energy, and synthetic sound level; waveform (first 50 ms) and FFT spectrum (0-1000 Hz) charts with the demo normal band. |
| **Alerts** | Alert cards with severity, type, timestamp, message, and risk factors; severity filter; canonical-field table. |
| **Simulation & Control** | Active scenario summary and list of all scenarios; **Confirmed Actuator State** panel; mock control buttons and form that return a *"Pending ESP32 confirmation"* receipt and a session-only request log. |

**Confirmed-state rule:** a requested command is never displayed as the applied actuator state. In mock mode the control panel does not publish anything and does not change the confirmed state shown.

**Simulation scenarios (mock fixtures)**

| # | Key | Fixture outcome |
| :-: | :--- | :--- |
| 1 | `normal` | Health 100, `HEALTHY`, risk `LOW`, no alerts |
| 2 | `high_temperature` | Health 85, `WARNING`, `HIGH_TEMPERATURE` alert |
| 3 | `high_humidity` | Health 88, `WARNING`, `HIGH_HUMIDITY` alert |
| 4 | `honey_production` | Health 100, `HEALTHY`, weight trend `INCREASING`, no alerts |
| 5 | `sudden_weight_loss` | Health 70, `WARNING`, risk `MEDIUM`, `SUDDEN_WEIGHT_LOSS` alert (`CRITICAL`) |
| 6 | `abnormal_sound` | Health 72, `WARNING`, risk `MEDIUM`, `ABNORMAL_SOUND` alert |
| 7 | `possible_swarming` | Health 42, `CRITICAL`, risk `HIGH`, `POSSIBLE_SWARMING` + weight + sound alerts |

These values are **hard-coded fixtures** in `dashboard/mock_data.py` that mirror the backend's rules. They are not computed by calling the backend.

---

## 13. Testing

Tests use `pytest` and need no external services. A test run was not recorded in this README, so run `pytest` locally to confirm results on your machine.

| Test file | What it covers |
| :--- | :--- |
| `test_schemas.py` | Valid and invalid telemetry, sound, and actuator payloads; enum and range checks; optional `soundLevel` |
| `test_hive_state_service.py` | State updates, telemetry/sound merging, per-device isolation, ordered history |
| `test_mqtt_client.py` | `handle_message` updates state for all three topics; telemetry triggers assessment and alert publishing (publish mocked) |
| `test_analysis.py` | Temperature, humidity, weight, and environment analysis on normal, abnormal, and gradual-increase data |
| `test_analysis_service.py` | Combined environment and weight analysis through `AnalysisService` |
| `test_colony.py` | Health Index, status, swarming risk (HIGH/MEDIUM/LOW), alerts, contract field checks, custom weights, clamping |
| `test_sound_analysis.py` | Audio generation, validation, FFT accuracy, determinism with seed, canonical payload, plot data, findings, plot-file smoke tests |
| `test_sound_bridge.py` | `SoundBridge` publishes the analysis payload to the sound-features topic (fake MQTT client) |
| `test_dashboard.py` | All 7 scenarios yield valid contract shapes, scenario consistency, mock control never mutates confirmed state, backend adapter is an explicit stub, dashboard imports no MQTT |

**Not covered by tests:** live broker connectivity and reconnection, real ESP32/Wokwi traffic, command publishing, persistence, and the Streamlit UI rendering itself.

---

## 14. Limitations

- **Simulation only.** No physical hive, sensors, or microphone. Wokwi/ESP32 firmware is not part of the analyzed repository.
- **Synthetic acoustics.** Audio is generated with NumPy; scenario parameters (e.g., 220 / 360 / 480 Hz primary components) are design choices, not measured bee characteristics.
- **Experimental indicators.** Health Index and Swarming Risk are rule-based heuristics with demo thresholds. They are not validated, not ML, and not diagnoses.
- **Dashboard is not connected to the backend.** It uses hard-coded mock fixtures; `BackendIntegrationAdapter` is a placeholder.
- **No control loop in the backend.** The `commands` topic constant exists, but no code publishes commands or consumes confirmation for them. The dashboard control panel is a mock.
- **No persistence or reports.** State lives in memory and the telemetry history grows without bound.
- **Whole-history weight analysis.** `analyze_weight` examines the *entire* in-memory history, with no sliding window. A past sudden drop remains in later analyses.
- **Sound can become stale.** Analysis runs only when telemetry arrives, using the most recent sound features regardless of their age.
- **Single-hive MQTT wiring.** `HiveStateService` supports multiple device IDs, but the client subscribes only to the `hive-01` topics.
- **Configuration not wired.** `.env.example` variables are not read by the code; the client has no authentication or TLS options and uses QoS 0.
- **Plot data not sent over MQTT.** The sound payload carries only the 7 scalar fields; waveform/FFT arrays are produced locally and would need a separate read interface for live dashboard use.
- **Schema strictness.** `lastCommandId` must be a non-empty string in `ActuatorsStatePayload`, while the team contract allows `null`. Messages with unexpected extra fields are rejected.
- **Unpinned dependencies.** `requirements.txt` has no version constraints.

---

## 15. Future Improvements

These are **not implemented**. They are drawn from the project plan and contracts.

- Deliver the Wokwi circuit and ESP32 firmware (DHT22, HX711 + load cell, LED, relay) with MQTT telemetry, command handling, and actuator-state reporting.
- Implement SQLite persistence (`twin_backend/storage/`) and a Daily Colony Health Summary report.
- Implement a backend `ControlService` that validates dashboard requests and publishes commands, closing the telemetry → analysis → command → actuator-state loop.
- Implement `BackendIntegrationAdapter` so the dashboard can switch from mock data to live backend data, including sound plot data and a report download.
- Read configuration from environment variables; add broker authentication/TLS and QoS 1 for commands.
- Bound the telemetry history and use a time window for weight analysis; handle stale sound data and duplicate/out-of-order messages.
- Support multiple hives (dynamic device IDs and topics).
- Pin dependency versions and add an end-to-end integration test and a backend entry point.

---

## 16. Team Contributions

Roles come from the team contract. The "Evidence" column states what is actually present in the analyzed repository. Add member names as appropriate.

| Member | Role | Evidence in the repository |
| :-: | :--- | :--- |
| **M1** | Hardware circuit design (Wokwi) | Not present in analyzed snapshot (no `firmware/` or `docs/wiring/`) |
| **M2** | ESP32 firmware and MQTT | Not present in analyzed snapshot (no firmware source) |
| **M3** | Python project and MQTT backend | `twin_backend/mqtt/`, `models/`, `services/` (state, analysis orchestration, sound bridge), `.env.example`, `requirements.txt`, related tests |
| **M4** | Synthetic data and sound analysis (FFT) | `twin_backend/analysis/sound/` (generator, FFT, plots, demo, sample JSON), `test_sound_analysis.py` |
| **M5** | Environmental and weight analysis | `twin_backend/analysis/environment/`, `test_analysis.py` |
| **M6** | Health Index and swarming detection | `twin_backend/analysis/colony/`, `test_colony.py` |
| **M7** | Dashboard and visualization | `dashboard/`, `test_dashboard.py` |
| **M8** | Database, daily reports, documentation | No SQLite, report, or `docs/` content in analyzed snapshot |

---

## 17. License

**No license has been specified.** No `LICENSE` file was found in the analyzed repository. Until the team chooses and adds one, the code is not licensed for reuse; default copyright applies. If this is an academic submission, confirm the preferred license with your instructor or team before publishing.

---

*Simulation-based academic project. All sensor data, audio, scores, and alerts are simulated or experimental and must not be used for real beekeeping decisions.*
