"""Section B — Live Monitoring interactive Plotly time-series charts."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.styles import CHART_COLORS, style_plotly_figure
from dashboard.mock_data import (
    DEMO_HIGH_HUMIDITY_PCT,
    DEMO_HIGH_TEMP_C,
    DEMO_SUDDEN_DROP_MIN_KG,
)
from dashboard.models import DashboardSnapshot, TelemetryPoint


def _telemetry_dataframe(history: list[TelemetryPoint]) -> pd.DataFrame:
    rows = [point.to_contract_dict() for point in history]
    df = pd.DataFrame(rows)
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestampUtc"], utc=True)
    return df


def build_temperature_chart(df: pd.DataFrame) -> go.Figure:
    """Create an interactive Plotly time-series chart for internal temperature."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["temperatureC"],
            mode="lines+markers",
            name="Temperature (°C)",
            line={"color": CHART_COLORS["temperature"], "width": 2.5},
            marker={"size": 6},
            hovertemplate="<b>%{x|%Y-%m-%d %H:%M UTC}</b><br>Temperature: %{y:.2f} °C<extra></extra>",
        )
    )
    fig.add_hline(
        y=DEMO_HIGH_TEMP_C,
        line_dash="dash",
        line_color=CHART_COLORS["threshold"],
        annotation_text=f"Demo High Threshold ({DEMO_HIGH_TEMP_C:.1f} °C)",
        annotation_position="top left",
    )

    y_min = min(float(df["temperatureC"].min()) - 1.5, 31.0)
    y_max = max(float(df["temperatureC"].max()) + 1.5, DEMO_HIGH_TEMP_C + 1.5)
    return style_plotly_figure(
        fig,
        title="Hive Temperature Over Time (Simulated Telemetry)",
        x_title="Timestamp (UTC)",
        y_title="Temperature (°C)",
        extra_layout={"yaxis": {"range": [y_min, y_max], "gridcolor": "rgba(148, 163, 184, 0.22)"}},
    )


def build_humidity_chart(df: pd.DataFrame) -> go.Figure:
    """Create an interactive Plotly time-series chart for relative humidity."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["humidityPct"],
            mode="lines+markers",
            name="Humidity (%)",
            line={"color": CHART_COLORS["humidity"], "width": 2.5},
            marker={"size": 6},
            hovertemplate="<b>%{x|%Y-%m-%d %H:%M UTC}</b><br>Humidity: %{y:.2f} %<extra></extra>",
        )
    )
    fig.add_hline(
        y=DEMO_HIGH_HUMIDITY_PCT,
        line_dash="dash",
        line_color=CHART_COLORS["threshold"],
        annotation_text=f"Demo High Threshold ({DEMO_HIGH_HUMIDITY_PCT:.1f} %)",
        annotation_position="top left",
    )

    y_min = max(0.0, min(float(df["humidityPct"].min()) - 5.0, 45.0))
    y_max = min(100.0, max(float(df["humidityPct"].max()) + 6.0, DEMO_HIGH_HUMIDITY_PCT + 5.0))
    return style_plotly_figure(
        fig,
        title="Hive Relative Humidity Over Time (Simulated Telemetry)",
        x_title="Timestamp (UTC)",
        y_title="Relative Humidity (%)",
        extra_layout={"yaxis": {"range": [y_min, y_max], "gridcolor": "rgba(148, 163, 184, 0.22)"}},
    )


def build_weight_chart(df: pd.DataFrame, weight_trend: str) -> go.Figure:
    """Create an interactive Plotly time-series chart for hive weight trend."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["weightKg"],
            mode="lines+markers",
            name="Hive Weight (kg)",
            line={"color": CHART_COLORS["weight"], "width": 2.5},
            marker={"size": 6},
            fill="tozeroy",
            fillcolor="rgba(217, 119, 6, 0.08)",
            hovertemplate="<b>%{x|%Y-%m-%d %H:%M UTC}</b><br>Weight: %{y:.2f} kg<extra></extra>",
        )
    )

    # Highlight the largest single-step drop if it crosses the demo sudden-drop rule.
    if len(df) >= 2:
        diffs = df["weightKg"].diff()
        min_diff = float(diffs.min())
        if min_diff <= -DEMO_SUDDEN_DROP_MIN_KG:
            drop_idx = diffs.idxmin()
            fig.add_annotation(
                x=df.loc[drop_idx, "timestamp"],
                y=df.loc[drop_idx, "weightKg"],
                text=f"Sudden drop ({min_diff:.2f} kg)",
                showarrow=True,
                arrowhead=2,
                ax=0,
                ay=-40,
                bgcolor="rgba(220, 38, 38, 0.90)",
                font={"color": "#ffffff", "size": 11},
            )

    y_min = float(df["weightKg"].min()) - 0.8
    y_max = float(df["weightKg"].max()) + 0.8
    return style_plotly_figure(
        fig,
        title=f"Hive Weight Trend Over Time — {weight_trend} (Simulated Telemetry)",
        x_title="Timestamp (UTC)",
        y_title="Weight (kg)",
        extra_layout={"yaxis": {"range": [y_min, y_max], "gridcolor": "rgba(148, 163, 184, 0.22)"}},
    )


def render_live_monitoring_section(snapshot: DashboardSnapshot) -> None:
    """Render Live Monitoring interactive charts and optional raw history table."""
    st.subheader("Live Monitoring")
    st.caption(
        f"Scenario: **{snapshot.scenario.label}** | "
        f"Points shown: {len(snapshot.telemetry_history)} readings "
        + (
            "(15-min simulated intervals, UTC)."
            if snapshot.data_mode == "MOCK_SIMULATION"
            else "(latest stored readings, UTC)."
        )
    )

    df = _telemetry_dataframe(snapshot.telemetry_history)
    if df.empty:
        st.info("No telemetry readings are available yet.")
        return

    col_temp, col_hum = st.columns(2)
    with col_temp:
        st.plotly_chart(build_temperature_chart(df), use_container_width=True)
    with col_hum:
        st.plotly_chart(build_humidity_chart(df), use_container_width=True)

    st.plotly_chart(
        build_weight_chart(df, snapshot.assessment.weight_trend),
        use_container_width=True,
    )

    with st.expander("View Telemetry History Table (Canonical JSON Fields)", expanded=False):
        display_cols = [
            "sequence",
            "timestampUtc",
            "deviceId",
            "temperatureC",
            "humidityPct",
            "weightKg",
        ]
        st.dataframe(df[display_cols], use_container_width=True, hide_index=True)
