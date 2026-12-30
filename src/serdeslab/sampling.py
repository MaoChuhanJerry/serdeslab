"""Sampling helpers shared by the simulator, metrics and plotting."""

from __future__ import annotations

import numpy as np


def sample_waveform(waveform: np.ndarray, positions: np.ndarray) -> np.ndarray:
    """Linearly interpolate a waveform at fractional sample positions."""

    x = np.asarray(waveform, dtype=float)
    pos = np.asarray(positions, dtype=float)
    if x.ndim != 1:
        raise ValueError("waveform must be one-dimensional")
    if x.size == 0:
        raise ValueError("waveform must not be empty")
    return np.interp(pos, np.arange(x.size, dtype=float), x)


def sample_positions(
    indices: np.ndarray,
    sps: int,
    phase: int,
    delay: int,
    jitter_ui: np.ndarray,
    offset_ui: float = 0.0,
) -> np.ndarray:
    """Waveform positions for the given transmitted symbol indices.

    ``offset_ui`` shifts the sampling clock by a fraction of a UI (used for
    the bathtub curve) and ``jitter_ui`` adds per-symbol clock jitter.
    """

    idx = np.asarray(indices, dtype=int)
    if np.any(idx < 0):
        raise ValueError("symbol indices must be non-negative")
    if idx.size and idx.max() >= jitter_ui.size:
        raise ValueError("symbol indices exceed the jitter array length")
    return (idx + delay + jitter_ui[idx] + offset_ui) * float(sps) + float(phase)


def eye_traces(
    waveform: np.ndarray,
    sps: int,
    phase: int,
    delay: int,
    jitter_ui: np.ndarray,
    indices: np.ndarray,
    x_ui: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Fold the waveform into an eye diagram centered on the sampling instant.

    Returns ``(x_ui, traces)`` where ``x_ui`` spans ``[-0.5, 0.5]`` UI and each
    row of ``traces`` is one (jittered) UI window.
    """

    idx = np.asarray(indices, dtype=int)
    if x_ui is None:
        x_ui = np.linspace(-0.5, 0.5, 2 * sps + 1)
    x_ui = np.asarray(x_ui, dtype=float)

    centers = (idx + delay + jitter_ui[idx]) * float(sps) + float(phase)
    positions = centers[:, None] + x_ui[None, :] * float(sps)
    values = sample_waveform(waveform, positions.ravel()).reshape(positions.shape)
    return x_ui, values
