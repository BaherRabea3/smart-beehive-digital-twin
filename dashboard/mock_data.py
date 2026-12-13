"""Deterministic mock data generator for Member 7 dashboard Simulation Mode.

All telemetry, synthetic audio signals, assessments, alerts, and confirmed
actuator fixtures generated here are MOCK DATA for independent M7 UI
development and demonstration.

Important project rules respected:
- All timestamps use ISO 8601 UTC format ending with ``Z``.
- All sound features and plot curves are clearly labeled as synthetic/simulated
  audio, never real microphone measurements.
- Health Index and Swarming Risk fixtures mirror the team's experimental
  rule-based thresholds and weights documented in the Team Contract and
  Integration Development Guide without duplicating M4/M5/M6 backend modules.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

import numpy as np

from dashboard.models import (
    ActuatorStateRecord,
    ActuatorStateValue,
    AlertRecord,
    AssessmentRecord,
    SYNTHETIC_AUDIO_LABEL,
    ScenarioDefinition,
    SoundAnalysisData,
    SoundPlotData,
    SoundScenario,
    SoundStatus,
    TelemetryPoint,
)

DEFAULT_DEVICE_ID = "hive-01"
DEFAULT_SCENARIO_KEY = "normal"

# Reference demo thresholds (mirrors documented team experimental settings).
DEMO_HIGH_TEMP_C = 36.0
DEMO_LOW_TEMP_C = 18.0
DEMO_HIGH_HUMIDITY_PCT = 75.0
DEMO_LOW_HUMIDITY_PCT = 35.0
DEMO_GRADUAL_GAIN_MIN_KG = 0.5
DEMO_SUDDEN_DROP_MIN_KG = 1.0
DEMO_NORMAL_FREQ_MIN_HZ = 180.0
DEMO_NORMAL_FREQ_MAX_HZ = 280.0

SCENARIOS: tuple[ScenarioDefinition, ...] = (
    ScenarioDefinition(
        key="normal",
        label="1. Normal",
        short_description=(
            "Stable brood-nest temperature, balanced humidity, steady hive weight, "
            "and normal synthetic acoustic profile."
        ),
        expected_outcome="HEALTHY (100/100), Swarming Risk LOW, no active alerts.",
    ),
    ScenarioDefinition(
        key="high_temperature",
        label="2. High Temperature",
        short_description=(
            "Internal hive temperature climbs steadily above the 36.0 °C experimental "
            "demo threshold while humidity, weight, and sound remain normal."
        ),
        expected_outcome="WARNING (85/100), HIGH_TEMPERATURE alert; fan confirmed ON.",
    ),
    ScenarioDefinition(
        key="high_humidity",
        label="3. High Humidity",
        short_description=(
            "Relative humidity rises above the 75.0 % experimental demo threshold "
            "with normal temperature, weight, and acoustic activity."
        ),
        expected_outcome="WARNING (88/100), HIGH_HUMIDITY alert; ventilation advised.",
    ),
    ScenarioDefinition(
        key="honey_production",
        label="4. Honey Production / Gradual Weight Increase",
        short_description=(
            "Gradual nectar/honey weight gain (+1.65 kg across the simulated window) "
            "with healthy temperature, humidity, and acoustic activity."
        ),
        expected_outcome="HEALTHY (100/100), positive weight trend, no sudden-loss alert.",
    ),
    ScenarioDefinition(
        key="sudden_weight_loss",
        label="5. Sudden Weight Loss",
        short_description=(
            "Abrupt -1.90 kg weight drop exceeding the 1.0 kg demo threshold while "
            "synthetic sound remains normal."
        ),
        expected_outcome="WARNING (70/100), Swarming Risk MEDIUM, CRITICAL weight-loss alert.",
    ),
    ScenarioDefinition(
        key="abnormal_sound",
        label="6. Abnormal Sound",
        short_description=(
            "Synthetic audio shifts to an elevated 360 Hz dominant frequency and high "
            "spectral energy while environmental and weight readings stay normal."
        ),
        expected_outcome="WARNING (72/100), Swarming Risk MEDIUM, ABNORMAL_SOUND alert.",
    ),
    ScenarioDefinition(
        key="possible_swarming",
        label="7. Possible Swarming",
        short_description=(
            "Combined sudden weight loss (-2.10 kg) and abnormal high-frequency "
            "synthetic swarming acoustic signature (480 Hz)."
        ),
        expected_outcome=(
            "CRITICAL (42/100), Swarming Risk HIGH (experimental heuristic), "
            "POSSIBLE_SWARMING + weight + sound alerts."
        ),
    ),
)

_SCENARIO_BY_KEY: dict[str, ScenarioDefinition] = {s.key: s for s in SCENARIOS}

_SOUND_PROFILES: dict[SoundScenario, dict[str, Any]] = {
    "normal": {
        "components": ((220.0, 0.15), (110.0, 0.06), (440.0, 0.05)),
        "noise_std": 0.02,
        "am_depth": 0.10,
        "am_rate_hz": 4.0,
        "status": "NORMAL",
    },
    "abnormal": {
        "components": ((360.0, 0.30), (180.0, 0.12), (720.0, 0.15), (540.0, 0.08)),
        "noise_std": 0.06,
        "am_depth": 0.30,
        "am_rate_hz": 7.0,
        "status": "ABNORMAL",
    },
    "simulated_swarming": {
        "components": ((480.0, 0.45), (960.0, 0.25), (240.0, 0.12), (720.0, 0.10)),
        "noise_std": 0.08,
        "am_depth": 0.45,
        "am_rate_hz": 11.0,
        "status": "ABNORMAL",
    },
}

# Fixed reference end-time for reproducible demo timestamps (ISO 8601 UTC).
_BASE_END_UTC = datetime(2026, 12, 12, 18, 30, 0, tzinfo=timezone.utc)
_NUM_POINTS = 24
_STEP_MINUTES = 15


def get_scenario_definition(scenario_key: str) -> ScenarioDefinition:
    """Return the ScenarioDefinition for ``scenario_key`` or raise ValueError."""
    if scenario_key not in _SCENARIO_BY_KEY:
        valid = ", ".join(_SCENARIO_BY_KEY)
        raise ValueError(f"Unknown scenario {scenario_key!r}. Valid options: {valid}.")
    return _SCENARIO_BY_KEY[scenario_key]


def _utc_timestamps(
    count: int = _NUM_POINTS,
    step_minutes: int = _STEP_MINUTES,
    end_time: datetime = _BASE_END_UTC,
) -> list[str]:
    start = end_time - timedelta(minutes=step_minutes * (count - 1))
    return [
        (start + timedelta(minutes=step_minutes * idx)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for idx in range(count)
    ]


def _build_synthetic_sound(
    device_id: str,
    timestamp_utc: str,
    sound_scenario: SoundScenario,
    seed: int,
    sample_rate: int = 4000,
    duration_seconds: float = 2.0,
) -> SoundAnalysisData:
    """Create deterministic mock synthetic waveform + FFT spectrum matching M4 schema."""
    profile = _SOUND_PROFILES[sound_scenario]
    rng = np.random.default_rng(seed)
    n_samples = int(round(duration_seconds * sample_rate))
    t = np.arange(n_samples, dtype=np.float64) / sample_rate

    buzz = np.zeros(n_samples, dtype=np.float64)
    for freq_hz, amp in profile["components"]:
        phase = rng.uniform(0.0, 2.0 * np.pi)
        buzz += amp * np.sin(2.0 * np.pi * freq_hz * t + phase)

    am_phase = rng.uniform(0.0, 2.0 * np.pi)
    envelope = 1.0 + profile["am_depth"] * np.sin(
        2.0 * np.pi * profile["am_rate_hz"] * t + am_phase
    )
    noise = rng.normal(0.0, profile["noise_std"], size=n_samples)
    signal = envelope * buzz + noise

    # Centered Hann-windowed single-sided rFFT (aligned with M4 convention).
    centered = signal - np.mean(signal)
    window = np.hanning(n_samples)
    spectrum = np.fft.rfft(centered * window)
    freqs = np.fft.rfftfreq(n_samples, d=1.0 / sample_rate)

    weights = np.full(spectrum.size, 2.0)
    weights[0] = 1.0
    if n_samples % 2 == 0 and spectrum.size > 1:
        weights[-1] = 1.0

    coherent_gain = float(np.mean(window))
    magnitudes = weights * np.abs(spectrum) / (n_samples * coherent_gain)

    peak_idx = 1 + int(np.argmax(magnitudes[1:]))
    dominant_hz = round(float(freqs[peak_idx]), 2)

    window_power = float(np.sum(window**2))
    spectral_energy = round(
        max(float(np.sum(weights * np.abs(spectrum) ** 2)) / (n_samples * window_power), 0.0),
        6,
    )

    rms = float(np.sqrt(np.mean(centered**2)))
    sound_level = round(
        min(max(60.0 + 20.0 * math.log10(max(rms, 1e-12) / 0.1), 0.0), 120.0),
        2,
    )

    # Lightweight plot arrays: first 50 ms waveform + 0..1000 Hz spectrum.
    n_wave = min(n_samples, int(round(0.05 * sample_rate)))
    band_mask = freqs <= 1000.0
    plot_data = SoundPlotData(
        time_axis_s=np.round(t[:n_wave], 6).tolist(),
        waveform=np.round(signal[:n_wave], 6).tolist(),
        frequencies_hz=np.round(freqs[band_mask], 4).tolist(),
        magnitudes=np.round(magnitudes[band_mask], 6).tolist(),
        sample_rate_hz=sample_rate,
        duration_seconds=duration_seconds,
    )

    sound_status: SoundStatus = profile["status"]
    return SoundAnalysisData(
        device_id=device_id,
        timestamp_utc=timestamp_utc,
        scenario=sound_scenario,
        dominant_frequency_hz=dominant_hz,
        spectral_energy=spectral_energy,
        sound_level=sound_level,
        sound_status=sound_status,
        plot_data=plot_data,
        is_synthetic=True,
        synthetic_label=SYNTHETIC_AUDIO_LABEL,
        normal_freq_min_hz=DEMO_NORMAL_FREQ_MIN_HZ,
        normal_freq_max_hz=DEMO_NORMAL_FREQ_MAX_HZ,
    )


def _telemetry_series(
    device_id: str,
    temps: list[float],
    hums: list[float],
    weights: list[float],
    seq_start: int = 101,
) -> list[TelemetryPoint]:
    timestamps = _utc_timestamps(len(temps))
    return [
        TelemetryPoint(
            device_id=device_id,
            timestamp_utc=ts,
            temperature_c=round(temp, 2),
            humidity_pct=round(hum, 2),
            weight_kg=round(wt, 2),
            sequence=seq_start + idx,
        )
        for idx, (ts, temp, hum, wt) in enumerate(zip(timestamps, temps, hums, weights))
    ]


def _scenario_spec(scenario_key: str) -> dict[str, Any]:
    """Return telemetry arrays and scenario metadata for each of the 7 scenarios."""
    x = np.linspace(0.0, 1.0, _NUM_POINTS)
    gentle_wave = np.sin(2.0 * np.pi * x)

    if scenario_key == "normal":
        temps = (34.1 + 0.25 * gentle_wave + 0.1 * np.cos(4.0 * np.pi * x)).tolist()
        hums = (58.5 - 1.2 * gentle_wave + 0.5 * np.sin(3.0 * np.pi * x)).tolist()
        weights = (26.35 + 0.08 * x + 0.02 * gentle_wave).tolist()
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights,
            "sound_scenario": "normal",
            "sound_seed": 42,
            "fan": "OFF",
            "led": "OFF",
            "last_command_id": "cmd-0101",
            "health_index": 100.0,
            "colony_status": "HEALTHY",
            "swarming_risk": "LOW",
            "risk_factors": [],
            "deductions": {"temperature": 0, "humidity": 0, "weight": 0, "acoustic": 0},
            "weight_trend": "STABLE",
            "summary": "All indicators normal (simulated data, experimental score).",
            "health_explanation": (
                "Experimental Health Index 100/100 -> HEALTHY. No risk factors detected."
            ),
            "swarming_explanation": "No swarming indicators detected.",
            "alerts_spec": [],
        }

    if scenario_key == "high_temperature":
        temps = (33.9 + 4.5 * (x**1.35) + 0.15 * gentle_wave).tolist()
        temps[-1] = 38.4
        hums = (59.0 - 3.0 * x + 0.6 * gentle_wave).tolist()
        weights = (26.50 - 0.04 * x + 0.02 * gentle_wave).tolist()
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights,
            "sound_scenario": "normal",
            "sound_seed": 43,
            "fan": "ON",
            "led": "ON",
            "last_command_id": "cmd-0102",
            "health_index": 85.0,
            "colony_status": "WARNING",
            "swarming_risk": "LOW",
            "risk_factors": ["HIGH_TEMPERATURE"],
            "deductions": {"temperature": 15, "humidity": 0, "weight": 0, "acoustic": 0},
            "weight_trend": "STABLE",
            "summary": (
                "WARNING: HIGH_TEMPERATURE. Swarming risk LOW (experimental heuristic)."
            ),
            "health_explanation": (
                "Experimental Health Index 85/100 -> WARNING. "
                "Deductions: HIGH_TEMPERATURE (-15)."
            ),
            "swarming_explanation": "No swarming indicators detected.",
            "alerts_spec": [
                (
                    "WARNING",
                    "HIGH_TEMPERATURE",
                    "High temperature inside the hive. Check ventilation; the fan may be turned on. "
                    f"(observed 38.4, threshold {DEMO_HIGH_TEMP_C})",
                    ["HIGH_TEMPERATURE"],
                ),
            ],
        }

    if scenario_key == "high_humidity":
        temps = (33.5 + 0.2 * gentle_wave).tolist()
        hums = (61.5 + 21.0 * (x**1.2) + 0.7 * gentle_wave).tolist()
        hums[-1] = 82.5
        weights = (26.60 + 0.06 * x + 0.02 * gentle_wave).tolist()
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights,
            "sound_scenario": "normal",
            "sound_seed": 44,
            "fan": "ON",
            "led": "OFF",
            "last_command_id": "cmd-0103",
            "health_index": 88.0,
            "colony_status": "WARNING",
            "swarming_risk": "LOW",
            "risk_factors": ["HIGH_HUMIDITY"],
            "deductions": {"temperature": 0, "humidity": 12, "weight": 0, "acoustic": 0},
            "weight_trend": "STABLE",
            "summary": (
                "WARNING: HIGH_HUMIDITY. Swarming risk LOW (experimental heuristic)."
            ),
            "health_explanation": (
                "Experimental Health Index 88/100 -> WARNING. "
                "Deductions: HIGH_HUMIDITY (-12)."
            ),
            "swarming_explanation": "No swarming indicators detected.",
            "alerts_spec": [
                (
                    "WARNING",
                    "HIGH_HUMIDITY",
                    "High humidity inside the hive. Check ventilation to avoid moisture buildup. "
                    f"(observed 82.5, threshold {DEMO_HIGH_HUMIDITY_PCT})",
                    ["HIGH_HUMIDITY"],
                ),
            ],
        }

    if scenario_key == "honey_production":
        temps = (34.4 + 0.3 * gentle_wave).tolist()
        hums = (59.5 - 0.8 * gentle_wave).tolist()
        weights = (25.20 + 1.65 * x + 0.03 * np.sin(4.0 * np.pi * x)).tolist()
        weights[0] = 25.20
        weights[-1] = 26.85
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights,
            "sound_scenario": "normal",
            "sound_seed": 45,
            "fan": "OFF",
            "led": "OFF",
            "last_command_id": "cmd-0104",
            "health_index": 100.0,
            "colony_status": "HEALTHY",
            "swarming_risk": "LOW",
            "risk_factors": [],
            "deductions": {"temperature": 0, "humidity": 0, "weight": 0, "acoustic": 0},
            "weight_trend": "INCREASING",
            "summary": (
                "All indicators normal; gradual weight gain (+1.65 kg) consistent with "
                "simulated honey production (experimental score)."
            ),
            "health_explanation": (
                "Experimental Health Index 100/100 -> HEALTHY. Gradual weight increase "
                "(+1.65 kg >= +0.5 kg) carries no penalty."
            ),
            "swarming_explanation": "No swarming indicators detected.",
            "alerts_spec": [],
        }

    if scenario_key == "sudden_weight_loss":
        temps = (34.4 + 0.25 * gentle_wave).tolist()
        hums = (60.5 + 0.9 * gentle_wave).tolist()
        weights_arr = np.full(_NUM_POINTS, 28.40, dtype=np.float64)
        weights_arr[:18] = 28.35 + 0.08 * np.linspace(0.0, 1.0, 18)
        weights_arr[18:] = [26.50, 26.48, 26.46, 26.47, 26.45, 26.45]
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights_arr.tolist(),
            "sound_scenario": "normal",
            "sound_seed": 46,
            "fan": "OFF",
            "led": "ON",
            "last_command_id": "cmd-0105",
            "health_index": 70.0,
            "colony_status": "WARNING",
            "swarming_risk": "MEDIUM",
            "risk_factors": ["SUDDEN_WEIGHT_LOSS"],
            "deductions": {"temperature": 0, "humidity": 0, "weight": 30, "acoustic": 0},
            "weight_trend": "DECREASING",
            "summary": (
                "WARNING: SUDDEN_WEIGHT_LOSS. Swarming risk MEDIUM (experimental heuristic)."
            ),
            "health_explanation": (
                "Experimental Health Index 70/100 -> WARNING. "
                "Deductions: SUDDEN_WEIGHT_LOSS (-30)."
            ),
            "swarming_explanation": (
                "Swarming risk MEDIUM (heuristic): only sudden weight loss detected."
            ),
            "alerts_spec": [
                (
                    "CRITICAL",
                    "SUDDEN_WEIGHT_LOSS",
                    "Sudden weight loss detected. Inspect the hive; possible swarming event. "
                    f"(observed 1.93 kg drop, threshold {DEMO_SUDDEN_DROP_MIN_KG} kg)",
                    ["SUDDEN_WEIGHT_LOSS"],
                ),
            ],
        }

    if scenario_key == "abnormal_sound":
        temps = (34.7 + 0.3 * gentle_wave).tolist()
        hums = (61.2 + 0.8 * gentle_wave).tolist()
        weights = (27.10 + 0.04 * gentle_wave).tolist()
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights,
            "sound_scenario": "abnormal",
            "sound_seed": 47,
            "fan": "OFF",
            "led": "ON",
            "last_command_id": "cmd-0106",
            "health_index": 72.0,
            "colony_status": "WARNING",
            "swarming_risk": "MEDIUM",
            "risk_factors": ["ABNORMAL_SOUND"],
            "deductions": {"temperature": 0, "humidity": 0, "weight": 0, "acoustic": 28},
            "weight_trend": "STABLE",
            "summary": (
                "WARNING: ABNORMAL_SOUND. Swarming risk MEDIUM (experimental heuristic)."
            ),
            "health_explanation": (
                "Experimental Health Index 72/100 -> WARNING. "
                "Deductions: ABNORMAL_SOUND (-28)."
            ),
            "swarming_explanation": (
                "Swarming risk MEDIUM (heuristic): only abnormal synthetic acoustic features detected."
            ),
            "alerts_spec": [
                (
                    "WARNING",
                    "ABNORMAL_SOUND",
                    "Abnormal synthetic sound features detected. Monitor the colony. "
                    "(observed 360.0 Hz, normal band 180-280 Hz)",
                    ["ABNORMAL_SOUND"],
                ),
            ],
        }

    if scenario_key == "possible_swarming":
        temps = (34.3 + 1.1 * x + 0.2 * gentle_wave).tolist()
        temps[-1] = 35.4
        hums = (61.0 + 2.5 * x + 0.6 * gentle_wave).tolist()
        weights_arr = np.full(_NUM_POINTS, 28.60, dtype=np.float64)
        weights_arr[:19] = 28.55 + 0.08 * np.linspace(0.0, 1.0, 19)
        weights_arr[19:] = [26.53, 26.50, 26.48, 26.47, 26.46]
        return {
            "temps": temps,
            "hums": hums,
            "weights": weights_arr.tolist(),
            "sound_scenario": "simulated_swarming",
            "sound_seed": 48,
            "fan": "OFF",
            "led": "ON",
            "last_command_id": "cmd-0107",
            "health_index": 42.0,
            "colony_status": "CRITICAL",
            "swarming_risk": "HIGH",
            "risk_factors": ["SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND"],
            "deductions": {"temperature": 0, "humidity": 0, "weight": 30, "acoustic": 28},
            "weight_trend": "DECREASING",
            "summary": (
                "CRITICAL: SUDDEN_WEIGHT_LOSS; ABNORMAL_SOUND. "
                "Swarming risk HIGH (experimental heuristic)."
            ),
            "health_explanation": (
                "Experimental Health Index 42/100 -> CRITICAL. "
                "Deductions: SUDDEN_WEIGHT_LOSS (-30), ABNORMAL_SOUND (-28)."
            ),
            "swarming_explanation": (
                "Possible swarming (heuristic): sudden weight loss together with "
                "abnormal synthetic acoustic features."
            ),
            "alerts_spec": [
                (
                    "CRITICAL",
                    "POSSIBLE_SWARMING",
                    "Possible swarming (experimental heuristic): inspect the hive.",
                    ["SUDDEN_WEIGHT_LOSS", "ABNORMAL_SOUND"],
                ),
                (
                    "CRITICAL",
                    "SUDDEN_WEIGHT_LOSS",
                    "Sudden weight loss detected. Inspect the hive; possible swarming event. "
                    f"(observed 2.10 kg drop, threshold {DEMO_SUDDEN_DROP_MIN_KG} kg)",
                    ["SUDDEN_WEIGHT_LOSS"],
                ),
                (
                    "WARNING",
                    "ABNORMAL_SOUND",
                    "Abnormal synthetic sound features detected. Monitor the colony. "
                    "(observed 480.0 Hz, normal band 180-280 Hz)",
                    ["ABNORMAL_SOUND"],
                ),
            ],
        }

    raise ValueError(f"Unsupported scenario key: {scenario_key!r}")


@lru_cache(maxsize=32)
def build_mock_scenario_bundle(
    scenario_key: str = DEFAULT_SCENARIO_KEY,
    device_id: str = DEFAULT_DEVICE_ID,
) -> dict[str, Any]:
    """Build a deterministic, internally consistent mock data bundle for a scenario."""
    scenario_def = get_scenario_definition(scenario_key)
    spec = _scenario_spec(scenario_def.key)

    telemetry_history = _telemetry_series(
        device_id=device_id,
        temps=spec["temps"],
        hums=spec["hums"],
        weights=spec["weights"],
    )
    latest_ts = telemetry_history[-1].timestamp_utc
    weight_change_kg = round(
        telemetry_history[-1].weight_kg - telemetry_history[0].weight_kg,
        2,
    )

    sound_data = _build_synthetic_sound(
        device_id=device_id,
        timestamp_utc=latest_ts,
        sound_scenario=spec["sound_scenario"],
        seed=spec["sound_seed"],
    )

    assessment = AssessmentRecord(
        device_id=device_id,
        timestamp_utc=latest_ts,
        health_index=float(spec["health_index"]),
        colony_status=spec["colony_status"],
        swarming_risk=spec["swarming_risk"],
        risk_factors=list(spec["risk_factors"]),
        summary=spec["summary"],
        component_deductions=dict(spec["deductions"]),
        health_explanation=spec["health_explanation"],
        swarming_explanation=spec["swarming_explanation"],
        weight_trend=spec["weight_trend"],
        weight_change_kg=weight_change_kg,
        is_experimental=True,
    )

    alerts = [
        AlertRecord(
            device_id=device_id,
            timestamp_utc=latest_ts,
            severity=severity,
            alert_type=alert_type,
            message=message,
            risk_factors=list(factors),
        )
        for severity, alert_type, message, factors in spec["alerts_spec"]
    ]

    fan_state: ActuatorStateValue = spec["fan"]
    led_state: ActuatorStateValue = spec["led"]
    confirmed_actuator_state = ActuatorStateRecord(
        device_id=device_id,
        timestamp_utc=latest_ts,
        fan=fan_state,
        led=led_state,
        last_command_id=spec["last_command_id"],
        confirmed_by_esp32=True,
    )

    return {
        "scenario": scenario_def,
        "telemetry_history": telemetry_history,
        "sound_data": sound_data,
        "assessment": assessment,
        "alerts": alerts,
        "confirmed_actuator_state": confirmed_actuator_state,
    }
