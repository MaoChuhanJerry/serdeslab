"""Small text-formatting helpers shared by the CLI and plots."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # avoid importing the simulator for formatting-only users
    from .link import LinkConfig


def format_baud(baud: float) -> str:
    for unit, scale in (("GBd", 1e9), ("MBd", 1e6), ("kBd", 1e3)):
        if baud >= scale:
            return f"{baud / scale:g} {unit}"
    return f"{baud:g} Bd"


def format_rate(value: float | None) -> str:
    """Compact human-readable error rate (e.g. ``6.1e-14`` or ``0.066``)."""

    if value is None:
        return "n/a"
    if not math.isfinite(value):
        return "n/a"
    if value == 0:
        return "0"
    if abs(value) < 1e-2 or abs(value) >= 1e3:
        return f"{value:.2e}"
    return f"{value:.3g}"


def equalization_label(config: "LinkConfig", include_dfe: bool = False) -> str:
    parts: list[str] = []
    if config.tx_ffe_taps:
        taps = ", ".join(f"{tap:g}" for tap in config.tx_ffe_taps)
        parts.append(f"Tx FFE [{taps}]")
    if config.ctle_db > 0:
        parts.append(f"CTLE {config.ctle_db:g} dB")
    if config.ffe_taps > 0:
        parts.append(f"{config.ffe_taps}-tap FFE")
    if include_dfe and config.dfe_taps > 0:
        parts.append(f"{config.dfe_taps}-tap DFE")
    return " + ".join(parts) if parts else "raw channel"


def scenario_line(config: "LinkConfig") -> str:
    parts = [
        f"PRBS{config.prbs_order}",
        f"{config.n_symbols:,} symbols",
        f"{config.sps} samples/UI",
        f"channel BW {config.channel_bw:g}x baud, order {config.channel_order}",
        "noise-free" if config.snr_db is None else f"SNR {config.snr_db:g} dB",
    ]
    jitter: list[str] = []
    if config.rj_ui > 0:
        jitter.append(f"RJ {config.rj_ui:g} UI rms")
    if config.dj_ui > 0:
        jitter.append(f"DJ {config.dj_ui:g} UI")
    if jitter:
        parts.append(" ".join(jitter))
    return " | ".join(parts)


def scenario_title(config: "LinkConfig") -> str:
    return f"{config.modulation.upper()} {format_baud(config.baud)}"
