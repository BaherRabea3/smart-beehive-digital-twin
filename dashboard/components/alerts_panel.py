"""Section D — Alerts display with severity, timestamp, message, and risk factors."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from dashboard.components.styles import STATUS_COLORS, status_badge_html
from dashboard.models import AlertRecord, DashboardSnapshot


def _render_alert_card(alert: AlertRecord) -> None:
    accent, _ = STATUS_COLORS.get(alert.severity, ("#475569", ""))
    factors_html = "".join(
        f'<span class="beehive-chip">{html.escape(f)}</span>'
        for f in alert.risk_factors
    )
    st.markdown(
        f"""
        <div class="beehive-alert-card" style="border-left-color: {accent};">
            <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:0.5rem; margin-bottom:0.45rem;">
                <div>
                    {status_badge_html(alert.severity)}
                    <strong style="margin-left:0.5rem; font-size:1.0rem;">{html.escape(alert.alert_type)}</strong>
                </div>
                <span style="font-size:0.82rem; opacity:0.8;">UTC: <code>{html.escape(alert.timestamp_utc)}</code></span>
            </div>
            <div style="margin-bottom:0.55rem; font-size:0.93rem;">
                {html.escape(alert.message)}
            </div>
            <div style="font-size:0.82rem;">
                <strong>Risk Factors:</strong> {factors_html if factors_html else "None"}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_alerts_section(snapshot: DashboardSnapshot) -> None:
    """Render active alerts with filtering and structured tabular summary."""
    alerts = snapshot.alerts
    st.subheader(f"Alerts ({len(alerts)})")

    if not alerts:
        st.success(
            f"No active alerts for scenario **{snapshot.scenario.label}**. "
            "All monitored indicators are within configured experimental demo limits."
        )
        return

    critical_count = sum(1 for a in alerts if a.severity == "CRITICAL")
    warning_count = sum(1 for a in alerts if a.severity == "WARNING")

    summary_cols = st.columns([1, 1, 2])
    summary_cols[0].metric("Critical Alerts", critical_count)
    summary_cols[1].metric("Warning Alerts", warning_count)
    severity_filter = summary_cols[2].multiselect(
        "Filter by Severity",
        options=["CRITICAL", "WARNING"],
        default=["CRITICAL", "WARNING"],
        key=f"alert_severity_filter_{snapshot.scenario.key}",
    )

    filtered = [a for a in alerts if a.severity in severity_filter]
    if not filtered:
        st.info("No alerts match the selected severity filter.")
        return

    for alert in filtered:
        _render_alert_card(alert)

    with st.expander("View Alerts Table (Canonical Contract Fields)", expanded=False):
        table_rows = [
            {
                "Alert Type": a.alert_type,
                "Severity": a.severity,
                "Timestamp (UTC)": a.timestamp_utc,
                "Message": a.message,
                "Risk Factors": ", ".join(a.risk_factors),
            }
            for a in filtered
        ]
        st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)
