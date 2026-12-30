"""Dark, oscilloscope-style plots for eyes and timing bathtubs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.ticker import NullLocator

from .labels import format_rate
from .link import LinkResult
from .metrics import LinkMetrics
from .patterns import LEVELS
from .sampling import eye_traces

BG = "#0b1220"
FG = "#e6edf3"
MUTED = "#94a3b8"
GRID = "#223047"
SPINE = "#2a3a52"
FOOTER = "#475569"

RAW_COLOR = "#f59e0b"
CTLE_COLOR = "#a78bfa"
EQ_COLOR = "#22d3ee"


@dataclass(frozen=True)
class EyePanel:
    """One eye-diagram panel."""

    result: LinkResult
    metrics: LinkMetrics
    label: str
    color: str = EQ_COLOR
    n_traces: int | None = None


@dataclass(frozen=True)
class BathtubCurve:
    """One bathtub curve."""

    metrics: LinkMetrics
    label: str
    color: str


def _style_axes(ax: plt.Axes) -> None:
    ax.set_facecolor(BG)
    ax.grid(True, color=GRID, linewidth=0.6, alpha=0.75)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color(SPINE)
        spine.set_linewidth(0.8)
    ax.tick_params(
        axis="both", colors=MUTED, labelsize=9, length=3, width=0.7, pad=3
    )


def _panel_indices(start: int, stop: int, count: int) -> np.ndarray:
    if stop <= start:
        raise ValueError("empty evaluation window")
    count = min(max(1, count), stop - start)
    return np.linspace(start, stop - 1, count, dtype=int)


def _eye_stats(metrics: LinkMetrics) -> str:
    return (
        f"Gaussian SER {format_rate(metrics.gaussian_ser_center)}"
        f"  |  eye width @ {format_rate(metrics.target_ser)}: "
        f"{metrics.eye_width:.2f} UI"
    )


def _add_eye_axis(ax: plt.Axes, panel: EyePanel, n_traces: int) -> None:
    result = panel.result
    config = result.config
    indices = _panel_indices(
        result.eval_start,
        result.eval_stop,
        panel.n_traces or n_traces,
    )
    x_ui, traces = eye_traces(
        result.waveform_eq,
        config.sps,
        result.timing.phase,
        result.timing.delay,
        result.jitter_ui,
        indices,
    )
    segments = [np.column_stack((x_ui, row)) for row in traces]
    collection = LineCollection(
        segments,
        colors=panel.color,
        linewidths=0.55,
        alpha=0.045,
        rasterized=True,
    )
    ax.add_collection(collection)

    levels = LEVELS[config.modulation]
    ax.set_xlim(-0.5, 0.5)
    ax.set_ylim(float(levels.min()) - 0.8, float(levels.max()) + 0.8)
    ax.set_xticks(np.linspace(-0.5, 0.5, 5))
    ax.set_yticks(levels)
    ax.axvline(0.0, color=MUTED, linewidth=0.7, linestyle=(0, (2, 3)), alpha=0.45)
    _style_axes(ax)
    ax.set_xlabel("Time (UI)", color=MUTED, fontsize=9.5, labelpad=4)
    ax.set_ylabel("Amplitude (level units)", color=MUTED, fontsize=9.5, labelpad=4)


def plot_eyes(
    panels: Sequence[EyePanel],
    path: str | Path,
    *,
    title: str,
    subtitle: str,
    n_traces: int = 3000,
    dpi: int = 160,
) -> Path:
    """Write one or more eye diagrams to a PNG file."""

    panels = list(panels)
    if not panels:
        raise ValueError("at least one eye panel is required")

    n = len(panels)
    fig = plt.figure(
        figsize=(max(10.0, 3.9 * n + 1.6), 6.2),
        facecolor=BG,
    )
    left, right = 0.065, 0.985
    gap = 0.055 if n > 1 else 0.0
    width = (right - left - gap * (n - 1)) / n
    axes_bottom, axes_top = 0.135, 0.78

    fig.text(
        left, 0.958, title, color=FG, fontsize=17, fontweight="bold", ha="left"
    )
    fig.text(left, 0.918, subtitle, color=MUTED, fontsize=9.8, ha="left")

    for index, panel in enumerate(panels):
        x0 = left + index * (width + gap)
        ax = fig.add_axes([x0, axes_bottom, width, axes_top - axes_bottom])
        _add_eye_axis(ax, panel, n_traces)

        fig.text(
            x0,
            0.858,
            panel.label,
            color=panel.color,
            fontsize=11.5,
            fontweight="bold",
            ha="left",
        )
        fig.text(
            x0,
            0.819,
            _eye_stats(panel.metrics),
            color=MUTED,
            fontsize=9.2,
            ha="left",
        )

    fig.text(
        0.985,
        0.014,
        "serdeslab",
        color=FOOTER,
        fontsize=8.5,
        ha="right",
    )

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi, facecolor=BG)
    plt.close(fig)
    return output


def plot_bathtub(
    curves: Sequence[BathtubCurve],
    path: str | Path,
    *,
    title: str,
    subtitle: str,
    dpi: int = 160,
) -> Path:
    """Write a timing bathtub comparison to a PNG file."""

    curves = list(curves)
    if not curves:
        raise ValueError("at least one bathtub curve is required")
    target = curves[0].metrics.target_ser
    if any(curve.metrics.target_ser != target for curve in curves):
        raise ValueError("all curves must use the same target SER")

    fig = plt.figure(figsize=(10.8, 6.2), facecolor=BG)
    ax = fig.add_axes([0.085, 0.135, 0.895, 0.645])
    _style_axes(ax)
    fig.text(0.085, 0.958, title, color=FG, fontsize=17, fontweight="bold")
    fig.text(0.085, 0.915, subtitle, color=MUTED, fontsize=9.8)

    floor = max(target / 100.0, 1e-20)
    ax.set_yscale("log")
    ax.set_xlim(-0.5, 0.5)
    ax.set_ylim(floor, 1.0)
    ax.set_xticks(np.linspace(-0.5, 0.5, 11))

    ax.yaxis.grid(True, which="major", color=GRID, linewidth=0.6, alpha=0.75)
    ax.yaxis.grid(False, which="minor")
    ax.yaxis.set_minor_locator(NullLocator())

    handles = []
    labels = []
    for curve in curves:
        visible = np.clip(curve.metrics.gaussian_ser, floor, 1.0)
        (line,) = ax.plot(
            curve.metrics.offsets,
            visible,
            color=curve.color,
            linewidth=2.0,
            zorder=3,
        )
        handles.append(line)
        labels.append(
            f"{curve.label} (eye width {curve.metrics.eye_width:.2f} UI)"
        )

    ax.axhline(
        target, color="#64748b", linewidth=1.0, linestyle=(0, (4, 4)), zorder=2
    )
    legend = fig.legend(
        handles=handles,
        labels=labels,
        loc="upper left",
        bbox_to_anchor=(0.085, 0.89),
        ncol=min(3, len(curves)),
        frameon=False,
        fontsize=9,
        handlelength=1.8,
        columnspacing=1.8,
    )
    for text in legend.get_texts():
        text.set_color(FG)

    ax.set_xlabel("Sampling offset (UI)", color=MUTED, fontsize=10, labelpad=4)
    ax.set_ylabel(
        "Symbol error rate (Gaussian fit)", color=MUTED, fontsize=10, labelpad=4
    )
    fig.text(0.985, 0.014, "serdeslab", color=FOOTER, fontsize=8.5, ha="right")

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi, facecolor=BG)
    plt.close(fig)
    return output
