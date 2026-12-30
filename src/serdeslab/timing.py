"""Simple timing recovery for simulation.

The data is known in a simulation, so instead of building a phase detector /
CDR loop we scan the sampling phase and symbol delay that best correlate the
received samples with the transmitted training symbols.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Timing:
    """Recovered sampling instant.

    The sample for transmitted symbol ``n`` is taken at
    ``(n + delay) * sps + phase`` waveform samples.
    """

    phase: int
    delay: int


def find_timing(
    waveform: np.ndarray,
    symbols: np.ndarray,
    sps: int,
    indices: np.ndarray,
    delay_range: range | None = None,
) -> Timing:
    """Find the fractional-UI phase and integer symbol delay with best correlation."""

    wf = np.asarray(waveform, dtype=float)
    sym = np.asarray(symbols, dtype=float)
    idx = np.asarray(indices, dtype=int)
    if idx.size == 0:
        raise ValueError("at least one training symbol is required")
    if sps <= 0:
        raise ValueError("sps must be positive")
    if delay_range is None:
        delay_range = range(-4, 13)

    reference = sym[idx]
    reference = reference - reference.mean()
    norm_ref = float(np.linalg.norm(reference))
    if norm_ref == 0.0:
        raise ValueError("training symbols have zero variance")

    best_corr = -np.inf
    best = Timing(phase=0, delay=0)
    for delay in delay_range:
        positions = (idx + delay) * sps
        if positions.min() < 0 or positions.max() + sps > wf.size:
            continue
        for phase in range(sps):
            samples = wf[positions + phase]
            centered = samples - samples.mean()
            norm_z = float(np.linalg.norm(centered))
            if norm_z == 0.0:
                continue
            corr = float(np.dot(centered, reference)) / (norm_z * norm_ref)
            if corr > best_corr:
                best_corr = corr
                best = Timing(phase=phase, delay=delay)

    if not np.isfinite(best_corr):
        raise ValueError("could not find a valid sampling phase; check margins/training data")
    return best
