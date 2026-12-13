"""Section A — Overview KPI cards and experimental assessment summary."""

from __future__ import annotations

import html

import streamlit as st

from dashboard.components.styles import (
    STATUS_COLORS,
    render_kpi_card,
    status_badge_html,
)
from dashboard.models import (
    DashboardSnapshot,
    EXPERIMENTAL_INDICATOR_DISCLAIMER,
)


def render_overview_section(snapshot: DashboardSnapshot) -> None:
    """Render Overview KPI cards and experimental indicator explanation."""
    latest = snapshot.latest_state.latest_telemetry
    history = snapshot.telemetry_history
    assessment = snapshot.assessment

    prev_point = history[-2] if len(history) >= 2 else latest
    temp_delta = latest.temperature_c - prev_point.temperature_c
    hum_delta = latest.humidity_pct - prev_point.humidity_pct

    st.subheader("Overview")
    st.markdown(
        f'<div class="beehive-disclaimer"><strong>Experimental Indicator Notice:</strong> '
        f"{html.escape(EXPERIMENTAL_INDICATOR_DISCLAIMER)}</div>",
        unsafe_allow_html=True,
    )

    row1 = st.columns(3)
    with row1[0]:
        temp_accent = "#dc2626" if "HIGH_TEMPERATURE" in assessment.risk_factors else "#ea580c"
        render_kpi_card(
            label="Temperature",
            value_html=f"{latest.temperature_c:.1f} °C",
            subtitle=f"{temp_delta:+.2f} °C vs previous reading | Demo high >= 36.0 °C",
            accent_color=temp_accent,
        )

    with row1[1]:
        hum_accent = "#dc2626" if "HIGH_HUMIDITY" in assessment.risk_factors else "#0284c7"
        render_kpi_card(
            label="Humidity",
            value_html=f"{latest.humidity_pct:.1f} %",
            subtitle=f"{hum_delta:+.2f} % vs previous reading | Demo high >= 75.0 %",
            accent_color=hum_accent,
        )

    with row1[2]:
        weight_accent = (
            "#dc2626" if "SUDDEN_WEIGHT_LOSS" in assessment.risk_factors else "#d97706"
        )
        render_kpi_card(
            label="Hive Weight",
            value_html=f"{latest.weight_kg:.2f} kg",
            subtitle=(
                f"Window change: {assessment.weight_change_kg:+.2f} kg "
                f"({assessment.weight_trend})"
            ),
            accent_color=weight_accent,
        )

    row2 = st.columns(3)
    colony_fg, _ = STATUS_COLORS.get(assessment.colony_status, ("#334155", ""))
    swarm_fg, _ = STATUS_COLORS.get(assessment.swarming_risk, ("#334155", ""))

    with row2[0]:
        render_kpi_card(
            label="Health Index (Experimental Rule-Based)",
            value_html=f"{assessment.health_index:.0f} <span style='font-size:1rem;opacity:0.7;'>/ 100</span>",
            subtitle="Heuristic score only — not a scientific diagnosis",
            accent_color=colony_fg,
        )

    with row2[1]:
        render_kpi_card(
            label="Colony Status (Experimental)",
            value_html=status_badge_html(assessment.colony_status),
            subtitle="HEALTHY >= 90 | WARNING 60-89 | CRITICAL < 60",
            accent_color=colony_fg,
        )

    with row2[2]:
        render_kpi_card(
            label="Swarming Risk (Experimental Heuristic)",
            value_html=status_badge_html(assessment.swarming_risk),
            subtitle="Rule-based indicator — not a biological diagnosis",
            accent_color=swarm_fg,
        )

    with st.expander("Assessment Summary & Experimental Rule Breakdown", expanded=False):
        st.markdown(f"**Summary:** {assessment.summary}")
        st.markdown(f"**Health Index Basis:** {assessment.health_explanation}")
        st.markdown(f"**Swarming Risk Basis:** {assessment.swarming_explanation}")

        if assessment.risk_factors:
            chips = "".join(
                f'<span class="beehive-chip">{html.escape(factor)}</span>'
                for factor in assessment.risk_factors
            )
            st.markdown(f"**Active Risk Factors:** {chips}", unsafe_allow_html=True)
        else:
            st.markdown("**Active Risk Factors:** None")

        if assessment.component_deductions:
            deduction_cols = st.columns(4)
            labels = (
                ("temperature", "Temperature Penalty"),
                ("humidity", "Humidity Penalty"),
                ("weight", "Weight Penalty"),
                ("acoustic", "Acoustic Penalty"),
            )
            for col, (key, title) in zip(deduction_cols, labels):
                pts = assessment.component_deductions.get(key, 0)
                col.metric(title, f"-{pts:.0f} pts" if pts else "0 pts")

        st.caption(
            f"Device ID: `{snapshot.device_id}` | Last Telemetry Timestamp (UTC): "
            f"`{latest.timestamp_utc}` | Reading Sequence: `{latest.sequence}`"
        )
