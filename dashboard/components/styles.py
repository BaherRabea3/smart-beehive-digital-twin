"""Shared visual styling, status palettes, and Plotly theming helpers."""

from __future__ import annotations

import html
from typing import Any

import plotly.graph_objects as go
import streamlit as st

STATUS_COLORS: dict[str, tuple[str, str]] = {
    # (foreground/accent, soft background)
    "HEALTHY": ("#15803d", "rgba(22, 163, 74, 0.14)"),
    "NORMAL": ("#15803d", "rgba(22, 163, 74, 0.14)"),
    "LOW": ("#15803d", "rgba(22, 163, 74, 0.14)"),
    "WARNING": ("#b45309", "rgba(245, 158, 11, 0.16)"),
    "MEDIUM": ("#b45309", "rgba(245, 158, 11, 0.16)"),
    "ABNORMAL": ("#b45309", "rgba(245, 158, 11, 0.16)"),
    "CRITICAL": ("#b91c1c", "rgba(220, 38, 38, 0.15)"),
    "HIGH": ("#b91c1c", "rgba(220, 38, 38, 0.15)"),
    "ON": ("#0369a1", "rgba(2, 132, 199, 0.15)"),
    "OFF": ("#475569", "rgba(100, 116, 139, 0.15)"),
    "PENDING": ("#9a3412", "rgba(234, 88, 12, 0.15)"),
}

CHART_COLORS = {
    "temperature": "#ea580c",
    "humidity": "#0284c7",
    "weight": "#d97706",
    "waveform": "#0f766e",
    "spectrum": "#7c3aed",
    "peak": "#dc2626",
    "threshold": "#dc2626",
    "normal_band": "rgba(22, 163, 74, 0.12)",
}


def inject_dashboard_styles() -> None:
    """Inject clean, theme-compatible CSS for KPI cards, banners, and badges."""
    st.markdown(
        """
        <style>
        .beehive-banner {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
            padding: 0.85rem 1.1rem;
            border-radius: 10px;
            border: 1px solid rgba(217, 119, 6, 0.40);
            background: linear-gradient(
                90deg,
                rgba(245, 158, 11, 0.14) 0%,
                rgba(217, 119, 6, 0.06) 100%
            );
            margin-bottom: 0.85rem;
        }
        .beehive-banner-title {
            font-weight: 700;
            font-size: 0.96rem;
            letter-spacing: 0.01em;
        }
        .beehive-disclaimer {
            padding: 0.65rem 0.95rem;
            border-radius: 8px;
            border-left: 4px solid #d97706;
            background: rgba(245, 158, 11, 0.09);
            font-size: 0.88rem;
            margin-bottom: 1rem;
        }
        .beehive-synthetic-banner {
            padding: 0.7rem 1rem;
            border-radius: 8px;
            border: 1px solid rgba(124, 58, 237, 0.45);
            background: rgba(124, 58, 237, 0.10);
            font-weight: 600;
            font-size: 0.92rem;
            margin-bottom: 1rem;
        }
        .beehive-kpi-card {
            border-radius: 10px;
            border: 1px solid rgba(148, 163, 184, 0.28);
            background: rgba(148, 163, 184, 0.06);
            padding: 0.9rem 1rem;
            height: 100%;
            margin-bottom: 0.6rem;
        }
        .beehive-kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            opacity: 0.78;
            margin-bottom: 0.35rem;
        }
        .beehive-kpi-value {
            font-size: 1.65rem;
            font-weight: 700;
            line-height: 1.2;
            margin-bottom: 0.3rem;
        }
        .beehive-kpi-sub {
            font-size: 0.78rem;
            opacity: 0.8;
        }
        .beehive-badge {
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            border: 1px solid currentColor;
        }
        .beehive-chip {
            display: inline-block;
            padding: 0.15rem 0.5rem;
            border-radius: 6px;
            font-size: 0.76rem;
            font-weight: 600;
            margin-right: 0.35rem;
            margin-bottom: 0.25rem;
            background: rgba(148, 163, 184, 0.18);
            border: 1px solid rgba(148, 163, 184, 0.35);
        }
        .beehive-alert-card {
            border-radius: 10px;
            border: 1px solid rgba(148, 163, 184, 0.28);
            border-left-width: 5px;
            padding: 0.9rem 1.05rem;
            margin-bottom: 0.75rem;
            background: rgba(148, 163, 184, 0.05);
        }
        .beehive-actuator-card {
            border-radius: 10px;
            border: 1px solid rgba(148, 163, 184, 0.30);
            padding: 1rem 1.1rem;
            background: rgba(148, 163, 184, 0.05);
            margin-bottom: 0.75rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_badge_html(label: str, tone: str | None = None) -> str:
    """Return an HTML status pill badge with accessible high-contrast styling."""
    key = (tone or label).upper()
    fg, bg = STATUS_COLORS.get(key, ("#334155", "rgba(100, 116, 139, 0.15)"))
    safe_label = html.escape(label)
    return (
        f'<span class="beehive-badge" style="color:{fg}; background:{bg};">'
        f"{safe_label}</span>"
    )


def render_kpi_card(
    label: str,
    value_html: str,
    subtitle: str,
    accent_color: str | None = None,
) -> None:
    """Render a consistent KPI card inside the current Streamlit column."""
    border_style = f"border-top: 3px solid {accent_color};" if accent_color else ""
    safe_label = html.escape(label)
    safe_sub = html.escape(subtitle)
    st.markdown(
        f"""
        <div class="beehive-kpi-card" style="{border_style}">
            <div class="beehive-kpi-label">{safe_label}</div>
            <div class="beehive-kpi-value">{value_html}</div>
            <div class="beehive-kpi-sub">{safe_sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_figure(
    fig: go.Figure,
    title: str,
    x_title: str,
    y_title: str,
    height: int = 330,
    extra_layout: dict[str, Any] | None = None,
) -> go.Figure:
    """Apply consistent responsive layout and typography to Plotly charts."""
    layout_kwargs: dict[str, Any] = {
        "title": {"text": title, "font": {"size": 15}},
        "height": height,
        "margin": {"l": 55, "r": 25, "t": 55, "b": 50},
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "hovermode": "x unified",
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
        },
        "xaxis": {
            "title": x_title,
            "gridcolor": "rgba(148, 163, 184, 0.22)",
            "showgrid": True,
        },
        "yaxis": {
            "title": y_title,
            "gridcolor": "rgba(148, 163, 184, 0.22)",
            "showgrid": True,
        },
    }
    if extra_layout:
        for key, value in extra_layout.items():
            if key in ("xaxis", "yaxis") and isinstance(value, dict):
                layout_kwargs[key] = {**layout_kwargs[key], **value}
            else:
                layout_kwargs[key] = value
    fig.update_layout(**layout_kwargs)
    return fig
