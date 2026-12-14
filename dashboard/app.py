"""Smart Beehive Digital Twin — Member 7 Streamlit Dashboard.

Run from the repository root:
    streamlit run dashboard/dashboard.py

Architecture:
- Uses ``DashboardDataProvider`` (currently ``MockDashboardDataProvider``) so
  the UI remains completely decoupled from mock fixtures and ready to switch
  to M3's backend read/control adapter once agreed M3 interfaces are available.
- Does NOT connect directly to the ESP32 or publish MQTT commands.
"""

from __future__ import annotations

import html
from pathlib import Path
import sys

# Ensure repository root is importable regardless of working directory.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import streamlit as st

from dashboard.components.alerts_panel import render_alerts_section
from dashboard.components.live_monitoring import render_live_monitoring_section
from dashboard.components.overview import render_overview_section
from dashboard.components.simulation_control import render_simulation_and_control_section
from dashboard.components.sound_analysis import render_sound_analysis_section
from dashboard.components.styles import inject_dashboard_styles, status_badge_html
from dashboard.data_provider import (
    DashboardDataProvider,
    MockDashboardDataProvider,
    NoLiveDataError,
)
from dashboard.sqlite_provider import SQLiteReadOnlyProvider
from dashboard.mock_data import DEFAULT_DEVICE_ID, DEFAULT_SCENARIO_KEY
from dashboard.models import ScenarioDefinition

_PROVIDER_SESSION_KEY = "m7_dashboard_provider"
SOURCE_MOCK = "Mock Simulation"
SOURCE_LIVE = "Live (read-only, SQLite)"


def get_data_provider(source: str = SOURCE_MOCK) -> DashboardDataProvider:
    """Return the session-scoped DashboardDataProvider for the chosen source."""
    key = f"{_PROVIDER_SESSION_KEY}:{source}"
    if key not in st.session_state:
        st.session_state[key] = (
            SQLiteReadOnlyProvider()
            if source == SOURCE_LIVE
            else MockDashboardDataProvider()
        )
    return st.session_state[key]


def _render_source_selector() -> str:
    """Render the data-source switch at the very top of the sidebar."""
    st.sidebar.title("Smart Beehive Twin")
    return st.sidebar.radio(
        "Data Source",
        options=[SOURCE_MOCK, SOURCE_LIVE],
        index=0,
        key="m7_data_source",
        help=(
            "Mock: deterministic simulation scenarios. Live: reads what the M3 "
            "backend stored in SQLite. The dashboard never talks to MQTT/ESP32."
        ),
    )


def _render_sidebar(
    provider: DashboardDataProvider,
) -> tuple[str, str, str]:
    """Render sidebar navigation, scenario selector, and view options."""
    is_live = provider.data_mode == "BACKEND_LIVE"
    st.sidebar.markdown(
        status_badge_html(provider.data_mode_label, tone="ON" if is_live else "WARNING"),
        unsafe_allow_html=True,
    )

    selected_scenario = DEFAULT_SCENARIO_KEY
    if is_live:
        st.sidebar.caption(
            "Read-only: shows data persisted by the M3 backend. Actuator "
            "commands are disabled until M3 ControlService exists."
        )
        st.sidebar.button("Refresh data", key="m7_refresh_live", use_container_width=True)
    else:
        st.sidebar.caption(
            "Mock data mode — deterministic scenarios for UI development and demos."
        )
        st.sidebar.divider()
        st.sidebar.markdown("### Simulation Scenario")

        scenarios: list[ScenarioDefinition] = provider.list_scenarios()
        scenario_keys = [s.key for s in scenarios]
        scenario_labels = {s.key: s.label for s in scenarios}

        selected_scenario = st.sidebar.selectbox(
            "Select Scenario",
            options=scenario_keys,
            index=scenario_keys.index(DEFAULT_SCENARIO_KEY),
            format_func=lambda key: scenario_labels[key],
            key="m7_selected_scenario",
        )

        active_def = next(s for s in scenarios if s.key == selected_scenario)
        st.sidebar.caption(active_def.short_description)

    st.sidebar.divider()
    st.sidebar.markdown("### Display Options")
    layout_mode = st.sidebar.radio(
        "Section Layout",
        options=["Tabbed View", "Full Page View"],
        index=0,
        key="m7_layout_mode",
        help="Tabbed View pins Overview at the top; Full Page View displays all sections vertically.",
    )

    device_id = DEFAULT_DEVICE_ID
    st.sidebar.divider()
    st.sidebar.markdown("### System Contract Info")
    st.sidebar.markdown(
        f"- **Device ID:** `{device_id}`\n"
        f"- **Data Provider:** `{type(provider).__name__}`\n"
        "- **Audio Source:** Synthetic / Simulated\n"
        "- **Actuator State:** Confirmed ESP32 only"
    )
    return device_id, selected_scenario, layout_mode


def _render_header(
    device_id: str,
    scenario_label: str,
    data_mode_label: str,
    timestamp_utc: str,
    colony_status: str,
) -> None:
    """Render main page title and Simulation Mode banner."""
    st.title("Smart Beehive Digital Twin — Monitoring & Visualization")
    st.markdown(
        f"""
        <div class="beehive-banner">
            <div>
                <div class="beehive-banner-title">{html.escape(data_mode_label)}</div>
                <div style="font-size:0.84rem; opacity:0.85;">
                    Hive: <code>{html.escape(device_id)}</code> &nbsp;|&nbsp;
                    Active Scenario: <strong>{html.escape(scenario_label)}</strong> &nbsp;|&nbsp;
                    Snapshot UTC: <code>{html.escape(timestamp_utc)}</code>
                </div>
            </div>
            <div>
                {status_badge_html(colony_status)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Streamlit application entrypoint."""
    st.set_page_config(
        page_title="Smart Beehive Digital Twin — Dashboard (M7)",
        page_icon="🐝",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_dashboard_styles()

    source = _render_source_selector()
    provider = get_data_provider(source)
    device_id, scenario_key, layout_mode = _render_sidebar(provider)
    try:
        snapshot = provider.get_dashboard_snapshot(
            device_id=device_id, scenario=scenario_key
        )
    except NoLiveDataError as error:
        st.title("Smart Beehive Digital Twin — Monitoring & Visualization")
        st.info(f"Waiting for backend data. {error}")
        st.stop()

    _render_header(
        device_id=snapshot.device_id,
        scenario_label=snapshot.scenario.label,
        data_mode_label=snapshot.data_mode_label,
        timestamp_utc=snapshot.latest_state.last_updated_utc,
        colony_status=snapshot.assessment.colony_status,
    )

    # Section A: Overview is always visible at the top so scenario changes update KPIs immediately.
    render_overview_section(snapshot)
    st.divider()

    alert_count = len(snapshot.alerts)
    if layout_mode == "Tabbed View":
        tab_monitoring, tab_sound, tab_alerts, tab_control = st.tabs(
            [
                "Live Monitoring",
                "Sound Analysis (Synthetic)",
                f"Alerts ({alert_count})",
                "Simulation & Control",
            ]
        )
        with tab_monitoring:
            render_live_monitoring_section(snapshot)
        with tab_sound:
            render_sound_analysis_section(snapshot)
        with tab_alerts:
            render_alerts_section(snapshot)
        with tab_control:
            render_simulation_and_control_section(snapshot, provider)
    else:
        render_live_monitoring_section(snapshot)
        st.divider()
        render_sound_analysis_section(snapshot)
        st.divider()
        render_alerts_section(snapshot)
        st.divider()
        render_simulation_and_control_section(snapshot, provider)


if __name__ == "__main__":
    main()
