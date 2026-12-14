"""Sections E & F — Simulation Scenario summary and Actuator Control UI.

Strict Digital Twin Feedback Rule (Team Contract Section 5.4 & Integration Guide Section 5.5):
- The Confirmed Actuator State display shows ONLY the state reported by the ESP32
  (from ``beehive/hive-01/actuators/state``; mock fixture during Simulation Mode).
- Control actions submit mock callbacks via ``DashboardDataProvider.request_actuator_control``
  and display ``Pending ESP32 confirmation``.
- A requested command is NEVER displayed as the applied/confirmed actuator state.
"""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from dashboard.components.styles import status_badge_html
from dashboard.data_provider import BackendIntegrationAdapter, DashboardDataProvider
from dashboard.models import (
    ActuatorStateValue,
    ControlCommandReceipt,
    DashboardSnapshot,
    PENDING_CONFIRMATION_LABEL,
)

COMMAND_HISTORY_SESSION_KEY = "m7_mock_pending_commands"


def _record_pending_command(receipt: ControlCommandReceipt) -> None:
    history: list[ControlCommandReceipt] = st.session_state.setdefault(
        COMMAND_HISTORY_SESSION_KEY,
        [],
    )
    history.insert(0, receipt)


def render_simulation_and_control_section(
    snapshot: DashboardSnapshot,
    provider: DashboardDataProvider,
) -> None:
    """Render Scenario overview, Confirmed Actuator State, and Mock Control Panel."""
    st.subheader("Simulation & Control")

    # ------------------------------------------------------------------
    # Active Simulation Scenario Summary (Section E)
    # ------------------------------------------------------------------
    is_mock = snapshot.data_mode == "MOCK_SIMULATION"

    if is_mock:
        st.markdown("#### Active Simulation Scenario")
        st.info(
            f"**{snapshot.scenario.label}** — {snapshot.scenario.short_description}\n\n"
            f"**Expected Demo Behavior:** {snapshot.scenario.expected_outcome}"
        )

        with st.expander("View All 7 Supported Simulation Scenarios", expanded=False):
            scenario_rows = [
                {
                    "Scenario": s.label,
                    "Key": s.key,
                    "Description": s.short_description,
                    "Expected Result": s.expected_outcome,
                }
                for s in provider.list_scenarios()
            ]
            st.dataframe(pd.DataFrame(scenario_rows), use_container_width=True, hide_index=True)

        st.divider()
    else:
        st.markdown("#### Data Source")
        st.info(
            f"**{snapshot.scenario.label}** — {snapshot.scenario.short_description}\n\n"
            "Scenario simulation is available in Mock mode only."
        )
        st.divider()

    # ------------------------------------------------------------------
    # Confirmed Actuator State vs. Mock Control Requests (Section F)
    # ------------------------------------------------------------------
    actuators = snapshot.confirmed_actuator_state
    col_state, col_controls = st.columns([1.05, 1.25], gap="large")

    with col_state:
        st.markdown("#### Confirmed Actuator State (ESP32)")
        st.caption(
            "Displays **only** confirmed state from `beehive/hive-01/actuators/state` "
            + ("(mock fixture in Simulation Mode). " if is_mock else "(as stored by the M3 backend). ")
            + "Requested commands never modify this panel until ESP32 confirmation "
            "is received via the M3 backend."
        )

        st.markdown(
            f"""
            <div class="beehive-actuator-card">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.65rem;">
                    <span style="font-weight:700; font-size:0.98rem;">Ventilation Fan (Relay)</span>
                    {status_badge_html(actuators.fan)}
                </div>
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.65rem;">
                    <span style="font-weight:700; font-size:0.98rem;">Status LED</span>
                    {status_badge_html(actuators.led)}
                </div>
                <hr style="margin:0.65rem 0; opacity:0.25;" />
                <div style="font-size:0.82rem; opacity:0.85;">
                    <div><strong>Source:</strong> {"ESP32 Confirmed State (Mock Fixture)" if is_mock else ("ESP32 Confirmed State (stored)" if actuators.confirmed_by_esp32 else "No ESP32 confirmation received yet")}</div>
                    <div><strong>Last Confirmed Command ID:</strong> <code>{html.escape(actuators.last_command_id or "N/A")}</code></div>
                    <div><strong>Confirmed Timestamp (UTC):</strong> <code>{html.escape(actuators.timestamp_utc)}</code></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_controls:
        if not provider.supports_control:
            st.markdown("#### Actuator Controls (Disabled)")
            st.info(
                "Read-only mode: the dashboard does not send commands. Control "
                "requests will be enabled once the M3 `ControlService` exists "
                "(commands must go through the backend, never directly to MQTT)."
            )
        else:
            st.markdown("#### Test Actuator Controls (Mock Callback Only)")
            st.caption(
                "UI testing controls only. Does **not** connect to ESP32 or publish MQTT "
                "directly. After M3 integration, requests route through M3 `ControlService`."
            )

            quick_cols = st.columns(2)
            if quick_cols[0].button(
                "Request Fan ON + LED ON",
                key="btn_quick_fan_on_led_on",
                use_container_width=True,
            ):
                receipt = provider.request_actuator_control(
                    device_id=snapshot.device_id,
                    fan="ON",
                    led="ON",
                    reason="MANUAL_VENTILATION_AND_ALERT_TEST",
                )
                _record_pending_command(receipt)

            if quick_cols[1].button(
                "Request Fan OFF + LED OFF",
                key="btn_quick_fan_off_led_off",
                use_container_width=True,
            ):
                receipt = provider.request_actuator_control(
                    device_id=snapshot.device_id,
                    fan="OFF",
                    led="OFF",
                    reason="MANUAL_RESET_TEST",
                )
                _record_pending_command(receipt)

            with st.form(key="custom_actuator_control_form", clear_on_submit=False):
                select_cols = st.columns(2)
                req_fan: ActuatorStateValue = select_cols[0].selectbox(
                    "Requested Fan State",
                    options=["ON", "OFF"],
                    index=0 if actuators.fan == "OFF" else 1,
                )
                req_led: ActuatorStateValue = select_cols[1].selectbox(
                    "Requested LED State",
                    options=["ON", "OFF"],
                    index=0 if actuators.led == "OFF" else 1,
                )
                reason = st.text_input(
                    "Command Reason",
                    value="MANUAL_DASHBOARD_TEST",
                    help="Sent in the canonical command JSON 'reason' field.",
                )
                submitted = st.form_submit_button(
                    "Send Simulated Command Request",
                    use_container_width=True,
                )
                if submitted:
                    receipt = provider.request_actuator_control(
                        device_id=snapshot.device_id,
                        fan=req_fan,
                        led=req_led,
                        reason=reason,
                    )
                    _record_pending_command(receipt)

    # ------------------------------------------------------------------
    # Pending ESP32 Confirmation Feedback & Command Request Log
    # ------------------------------------------------------------------
    pending_commands: list[ControlCommandReceipt] = st.session_state.get(
        COMMAND_HISTORY_SESSION_KEY,
        [],
    )
    if is_mock and pending_commands:
        latest_cmd = pending_commands[0]
        st.warning(
            f"**{PENDING_CONFIRMATION_LABEL}** — Mock command `{latest_cmd.command_id}` "
            f"(requested Fan: `{latest_cmd.requested_fan}`, LED: `{latest_cmd.requested_led}`, "
            f"reason: `{latest_cmd.reason}`) recorded at `{latest_cmd.timestamp_utc}`. "
            "Confirmed actuator state above remains unchanged until ESP32 confirms."
        )

        header_col, clear_col = st.columns([4, 1])
        header_col.markdown("##### Simulated Command Request Log")
        if clear_col.button("Clear Log", key="btn_clear_mock_cmd_log", use_container_width=True):
            st.session_state[COMMAND_HISTORY_SESSION_KEY] = []
            st.rerun()

        log_rows = [
            {
                "Command ID": cmd.command_id,
                "Timestamp (UTC)": cmd.timestamp_utc,
                "Requested Fan": cmd.requested_fan,
                "Requested LED": cmd.requested_led,
                "Reason": cmd.reason,
                "Status": cmd.status_message,
            }
            for cmd in pending_commands
        ]
        st.dataframe(pd.DataFrame(log_rows), use_container_width=True, hide_index=True)

    # ------------------------------------------------------------------
    # Future M3 Backend Integration Boundary Info
    # ------------------------------------------------------------------
    if is_mock:
        with st.expander("M3 Backend Integration Boundary (Readiness Status)", expanded=False):
            st.markdown(
                "The dashboard reads data exclusively through `DashboardDataProvider`. "
                "Currently active provider: **`MockDashboardDataProvider`** (Simulation Mode)."
            )
            st.markdown("Planned live adapter (`BackendIntegrationAdapter`) awaits:")
            for item in BackendIntegrationAdapter.INTEGRATION_REQUIREMENTS:
                st.markdown(f"- {item}")
