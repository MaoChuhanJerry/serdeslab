"""Least-squares FFE design and a decision-feedback equalizer.

The FFE is symbol-spaced.  It is trained on a known prefix of the data and
applied as a causal FIR, with a configurable delay so that the taps can reach
across the main cursor.  The DFE coefficients are fitted on the same training
prefix and then run decision-directed for evaluation.
"""

from __future__ import annotations

import numpy as np

from .patterns import LEVELS, THRESHOLDS


def _ridge_solve(X: np.ndarray, target: np.ndarray, ridge: float) -> np.ndarray:
    """Solve a possibly ill-conditioned least-squares problem with tiny ridge."""

    gram = X.T @ X
    scale = float(np.trace(gram)) / max(1, gram.shape[0])
    regularization = max(float(ridge) * scale, 1e-18)
    augmented = gram + regularization * np.eye(gram.shape[0])
    rhs = X.T @ target
    try:
        return np.linalg.solve(augmented, rhs)
    except np.linalg.LinAlgError:
        return np.linalg.lstsq(augmented, rhs, rcond=None)[0]


def design_ffe(
    samples: np.ndarray,
    symbols: np.ndarray,
    taps: int,
    delay: int,
    start: int,
    stop: int,
    ridge: float = 1e-9,
) -> np.ndarray:
    """Fit a causal symbol-spaced FFE by least squares.

    The objective is ``sum((sum_k f[k] * samples[n-k]) - symbols[n-delay])**2``
    for ``start <= n < stop``.
    """

    samples = np.asarray(samples, dtype=float)
    symbols = np.asarray(symbols, dtype=float)
    if taps < 1:
        raise ValueError("taps must be at least 1")
    if delay < 0:
        raise ValueError("delay must be non-negative")
    if stop <= start:
        raise ValueError("empty training interval")
    if start - (taps - 1) < 0:
        raise ValueError("training start is too close to the beginning of the samples")
    if start - delay < 0:
        raise ValueError("delay is larger than the training start index")
    if stop - delay > symbols.size or stop > samples.size:
        raise ValueError("training interval exceeds the available data")

    idx = np.arange(start, stop)
    columns = [samples[idx - k] for k in range(taps)]
    X = np.column_stack(columns)
    target = symbols[idx - delay]
    return _ridge_solve(X, target, ridge)


def design_dfe(
    ffe_output: np.ndarray,
    symbols: np.ndarray,
    delay: int,
    taps: int,
    start: int,
    stop: int,
    ridge: float = 1e-9,
) -> np.ndarray:
    """Fit decision-feedback taps on the residual of the FFE output.

    Residual ``r[n] = y[n] - s[n-delay]`` is regressed on the already-decided
    symbols ``s[n-delay-k]``; the returned taps are subtracted from the FFE
    output at run time.
    """

    if taps < 1:
        return np.empty(0, dtype=float)
    if delay < 0:
        raise ValueError("delay must be non-negative")
    if stop <= start:
        raise ValueError("empty training interval")
    if start - delay - taps < 0:
        raise ValueError("training start is too close to the beginning of the symbols")
    if stop - delay > symbols.size or stop > ffe_output.size:
        raise ValueError("training interval exceeds the available data")

    idx = np.arange(start, stop)
    residual = ffe_output[idx] - symbols[idx - delay]
    columns = [symbols[idx - delay - k] for k in range(1, taps + 1)]
    X = np.column_stack(columns)
    return _ridge_solve(X, residual, ridge)


def apply_fir_samples(samples: np.ndarray, taps: np.ndarray) -> np.ndarray:
    """Causal FIR at symbol rate: y[n] = sum_k taps[k] * samples[n-k]."""

    x = np.asarray(samples, dtype=float)
    h = np.asarray(taps, dtype=float)
    if h.size == 0:
        raise ValueError("taps must not be empty")
    out = np.zeros_like(x, dtype=float)
    for k, tap in enumerate(h):
        if tap == 0.0:
            continue
        if k == 0:
            out += tap * x
        elif k < x.size:
            out[k:] += tap * x[:-k]
    return out


def apply_fir_waveform(
    waveform: np.ndarray, taps: np.ndarray, sps: int, delay_symbols: int = 0
) -> np.ndarray:
    """Apply symbol-spaced FFE taps to an oversampled waveform.

    ``delay_symbols`` is an optional extra integer-UI delay; it is only used
    when the caller wants the equalized waveform time-aligned with the FFE's
    target symbols.  The eye diagrams do not need it.
    """

    x = np.asarray(waveform, dtype=float)
    h = np.asarray(taps, dtype=float)
    if h.size == 0:
        raise ValueError("taps must not be empty")
    out = np.zeros_like(x, dtype=float)
    for k, tap in enumerate(h):
        if tap == 0.0:
            continue
        shift = (k + delay_symbols) * sps
        if shift < 0:
            raise ValueError("delay_symbols must be non-negative")
        if shift == 0:
            out += tap * x
        elif shift < x.size:
            out[shift:] += tap * x[:-shift]
    return out


def apply_dfe_decision_directed(
    fe_output: np.ndarray,
    symbols: np.ndarray,
    modulation: str,
    delay: int,
    taps: np.ndarray,
    start: int,
    stop: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Run a DFE with decision feedback, evaluated on indices ``[start, stop)``.

    Returns ``(post_dfe_values, decisions)`` where ``decisions`` corresponds to
    target symbols ``start - delay ... stop - delay - 1``.  History before the
    evaluation window is seeded with the known transmitted symbols (the
    training prefix), exactly as a receiver's DFE would be warmed up.
    """

    fe_output = np.asarray(fe_output, dtype=float)
    symbols = np.asarray(symbols, dtype=float)
    coeffs = np.asarray(taps, dtype=float)
    if modulation not in LEVELS:
        raise ValueError(f"unknown modulation {modulation!r}")
    if stop <= start:
        raise ValueError("empty evaluation interval")
    if delay < 0:
        raise ValueError("delay must be non-negative")
    target_start = start - delay
    if target_start < 0:
        raise ValueError("delay is larger than the evaluation start index")
    history = max(0, coeffs.size)
    if target_start - history < 0:
        raise ValueError("evaluation start is too close to the beginning of the symbols")
    if stop - delay > symbols.size or stop > fe_output.size:
        raise ValueError("evaluation interval exceeds the available data")

    levels = LEVELS[modulation]
    thresholds = THRESHOLDS[modulation]

    decisions = np.empty_like(symbols, dtype=float)
    decisions[:target_start] = symbols[:target_start]

    out = np.empty(stop - start, dtype=float)
    for offset, n in enumerate(range(start, stop)):
        target_index = n - delay
        value = float(fe_output[n])
        for k in range(1, history + 1):
            value -= float(coeffs[k - 1]) * decisions[target_index - k]
        level_index = int(np.digitize(value, thresholds))
        decisions[target_index] = levels[level_index]
        out[offset] = value

    return out, decisions[target_start : stop - delay]
