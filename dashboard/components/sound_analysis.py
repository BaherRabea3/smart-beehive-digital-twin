"""Section C — Synthetic Sound Analysis metrics, waveform, and FFT spectrum."""

from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.styles import (
    CHART_COLORS,
    STATUS_COLORS,
    render_kpi_card,
    status_badge_html,
    style_plotly_figure,
)
from dashboard.models import (
    DashboardSnapshot,
    SYNTHETIC_AUDIO_LABEL,
    SoundAnalysisData,
)


def build_waveform_chart(sound: SoundAnalysisData) -> go.Figure:
    """Create an interactive Plotly waveform chart for the synthetic audio snippet."""
    time_ms = [t * 1000.0 for t in sound.plot_data.time_axis_s]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=time_ms,
            y=sound.plot_data.waveform,
            mode="lines",
            name="Synthetic Waveform",
            line={"color": CHART_COLORS["waveform"], "width": 1.8},
            hovertemplate="Time: %{x:.2f} ms<br>Amplitude: %{y:.4f}<extra></extra>",
        )
    )
    return style_plotly_figure(
        fig,
        title=f"Time-Domain Waveform — {SYNTHETIC_AUDIO_LABEL}",
        x_title="Time (ms)",
        y_title="Normalized Amplitude",
        height=340,
    )


def build_fft_spectrum_chart(sound: SoundAnalysisData) -> go.Figure:
    """Create an interactive Plotly single-sided FFT magnitude spectrum chart."""
    freqs = sound.plot_data.frequencies_hz
    mags = sound.plot_data.magnitudes

    fig = go.Figure()
    fig.add_vrect(
        x0=sound.normal_freq_min_hz,
        x1=sound.normal_freq_max_hz,
        fillcolor=CHART_COLORS["normal_band"],
        line_width=0,
        annotation_text="Demo Normal Band (180-280 Hz)",
        annotation_position="top left",
    )
    fig.add_trace(
        go.Scatter(
            x=freqs,
            y=mags,
            mode="lines",
            name="FFT Magnitude",
            line={"color": CHART_COLORS["spectrum"], "width": 2.0},
            fill="tozeroy",
            fillcolor="rgba(124, 58, 237, 0.10)",
            hovertemplate="Frequency: %{x:.1f} Hz<br>Magnitude: %{y:.5f}<extra></extra>",
        )
    )

    if freqs and mags:
        # Locate closest plotted bin to the reported dominant frequency for clear annotation.
        peak_idx = min(
            range(len(freqs)),
            key=lambda i: abs(freqs[i] - sound.dominant_frequency_hz),
        )
        peak_freq = freqs[peak_idx]
        peak_mag = mags[peak_idx]
        fig.add_trace(
            go.Scatter(
                x=[peak_freq],
                y=[peak_mag],
                mode="markers+text",
                name="Dominant Peak",
                marker={"color": CHART_COLORS["peak"], "size": 10, "symbol": "diamond"},
                text=[f"{sound.dominant_frequency_hz:.1f} Hz"],
                textposition="top center",
                hovertemplate="Dominant Peak: %{x:.1f} Hz<br>Magnitude: %{y:.5f}<extra></extra>",
            )
        )

    return style_plotly_figure(
        fig,
        title=f"FFT Frequency Spectrum — {SYNTHETIC_AUDIO_LABEL}",
        x_title="Frequency (Hz)",
        y_title="Single-Sided Amplitude",
        height=340,
    )


def render_sound_analysis_section(snapshot: DashboardSnapshot) -> None:
    """Render synthetic acoustic KPI cards, waveform, and FFT spectrum charts."""
    sound = snapshot.sound_data

    st.subheader("Sound Analysis")
    st.markdown(
        f'<div class="beehive-synthetic-banner">'
        f"Notice: {html.escape(SYNTHETIC_AUDIO_LABEL)} "
        f"(Generated programmatically via NumPy/FFT for demonstration; no physical INMP441 microphone is connected.)"
        f"</div>",
        unsafe_allow_html=True,
    )

    if snapshot.data_mode == "BACKEND_LIVE":
        st.caption(
            "Live mode: metric values are the stored synthetic sound features. "
            "Waveform/FFT curves are regenerated from the stored scenario (fixed "
            "seed) because plot arrays are not persisted, so they illustrate the "
            "scenario and may differ slightly from the stored values."
        )

    status_fg, _ = STATUS_COLORS.get(sound.sound_status, ("#334155", ""))
    cols = st.columns(4)
    with cols[0]:
        render_kpi_card(
            label="Sound Status (Synthetic)",
            value_html=status_badge_html(sound.sound_status),
            subtitle=f"Synthetic profile: {sound.scenario}",
            accent_color=status_fg,
        )
    with cols[1]:
        render_kpi_card(
            label="Dominant Frequency",
            value_html=f"{sound.dominant_frequency_hz:.1f} Hz",
            subtitle=(
                f"Demo normal band: {sound.normal_freq_min_hz:.0f}-"
                f"{sound.normal_freq_max_hz:.0f} Hz"
            ),
            accent_color=status_fg,
        )
    with cols[2]:
        render_kpi_card(
            label="Spectral Energy",
            value_html=f"{sound.spectral_energy:.4f}",
            subtitle="Parseval-normalized synthetic energy (demo <= 0.04)",
            accent_color=status_fg,
        )
    with cols[3]:
        level_text = (
            f"{sound.sound_level:.1f} dB*" if sound.sound_level is not None else "N/A"
        )
        render_kpi_card(
            label="Sound Level (Synthetic)",
            value_html=level_text,
            subtitle="*Synthetic dB-like index, not calibrated SPL",
            accent_color=status_fg,
        )

    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(build_waveform_chart(sound), use_container_width=True)
    with chart_cols[1]:
        st.plotly_chart(build_fft_spectrum_chart(sound), use_container_width=True)

    st.caption(
        f"Synthetic Audio Metadata — Sample Rate: `{sound.plot_data.sample_rate_hz} Hz` | "
        f"Signal Window: `{sound.plot_data.duration_seconds:.1f} s` (50 ms waveform preview, 0-1000 Hz FFT) | "
        f"Timestamp (UTC): `{sound.timestamp_utc}` | **{SYNTHETIC_AUDIO_LABEL}**"
    )
