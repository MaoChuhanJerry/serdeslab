"""Link metrics: symbol errors, eye height and timing bathtubs."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .equalizers import apply_dfe_decision_directed, apply_fir_samples
from .link import LinkResult
from .patterns import LEVELS, THRESHOLDS, slice_index
from .sampling import sample_positions, sample_waveform

_ERFC = np.vectorize(math.erfc, otypes=[float])


def qfunc(x: np.ndarray | float) -> np.ndarray | float:
    """Gaussian Q-function, Q(x) = 0.5 * erfc(x / sqrt(2))."""

    result = 0.5 * _ERFC(np.asarray(x, dtype=float) / math.sqrt(2.0))
    return result


def _measured_ser(
    values: np.ndarray, target_levels: np.ndarray, modulation: str
) -> float:
    received = slice_index(values, modulation)
    expected = slice_index(target_levels, modulation)
    return float(np.mean(received != expected))


def _gaussian_ser(
    values: np.ndarray, target_levels: np.ndarray, modulation: str
) -> float:
    """Per-level Gaussian fit to the symbol error rate.

    For each transmitted level, sample mean and standard deviation are fitted
    and the tail mass outside the slicer's decision region is estimated with
    the Q-function.  This is the usual Q-factor style extrapolation of a
    bathtub; it assumes the residual is Gaussian, which is an approximation
    for an ISI-limited link.
    """

    levels = LEVELS[modulation]
    thresholds = THRESHOLDS[modulation]
    expected_idx = slice_index(target_levels, modulation)
    received_idx = slice_index(values, modulation)
    total = values.size
    if total == 0:
        return float("nan")

    ser = 0.0
    for level_index in range(levels.size):
        selected = expected_idx == level_index
        count = int(selected.sum())
        if count == 0:
            continue

        samples = values[selected]
        mu = float(samples.mean())
        sigma = float(samples.std())
        if sigma > 1e-15:
            error = 0.0
            if level_index > 0:
                error += float(qfunc((mu - thresholds[level_index - 1]) / sigma))
            if level_index < thresholds.size:
                error += float(qfunc((thresholds[level_index] - mu) / sigma))
            error = min(error, 1.0)
        else:
            # Degenerate, noise-free case: fall back to the hard slicer.
            error = float(np.mean(received_idx[selected] != level_index))
        ser += (count / total) * error
    return float(ser)


def _eye_height(values: np.ndarray, target_levels: np.ndarray, modulation: str) -> float:
    """Worst-case vertical opening between adjacent levels, in level units."""

    expected_idx = slice_index(target_levels, modulation)
    mean = np.full(LEVELS[modulation].size, np.nan)
    spread = np.full(LEVELS[modulation].size, np.nan)
    for level_index in range(mean.size):
        samples = values[expected_idx == level_index]
        if samples.size:
            mean[level_index] = float(samples.mean())
            spread[level_index] = float(samples.std())

    openings = []
    for level_index in range(1, mean.size):
        if np.isfinite(mean[level_index - 1]) and np.isfinite(mean[level_index]):
            lower_edge = mean[level_index - 1] + 3.0 * spread[level_index - 1]
            upper_edge = mean[level_index] - 3.0 * spread[level_index]
            openings.append(upper_edge - lower_edge)
    if not openings:
        return float("nan")
    return float(min(openings))


def _eye_width(offsets: np.ndarray, curve: np.ndarray, target: float) -> float:
    """Horizontal opening at ``curve <= target`` around zero sampling offset."""

    center = int(np.argmin(np.abs(offsets)))
    if not np.isfinite(curve[center]) or curve[center] > target:
        return 0.0

    def crossing(step: int) -> float:
        i = center
        while 0 <= i + step < offsets.size:
            j = i + step
            if curve[j] > target:
                a = float(max(curve[i], 1e-300))
                b = float(max(curve[j], 1e-300))
                log_target = math.log10(target)
                fa = math.log10(a)
                fb = math.log10(b)
                if fb == fa:
                    fraction = 0.5
                else:
                    fraction = (log_target - fa) / (fb - fa)
                fraction = float(np.clip(fraction, 0.0, 1.0))
                return float(offsets[i] + fraction * (offsets[j] - offsets[i]))
            i = j
        return float(offsets[-1] if step > 0 else offsets[0])

    left = crossing(-1)
    right = crossing(1)
    return max(0.0, float(right - left))


def _bathtub_curves(
    result: LinkResult, offsets: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Compute Gaussian-fit and measured SER at each sampling offset."""

    modulation = result.config.modulation
    sps = result.config.sps
    history = max(0, result.ffe.size - 1)
    source_indices = np.arange(result.eval_start - history, result.eval_stop)
    targets = result.symbols[
        result.eval_start - result.ffe_delay : result.eval_stop - result.ffe_delay
    ]

    gaussian = np.empty(offsets.size, dtype=float)
    measured = np.empty(offsets.size, dtype=float)

    for i, offset in enumerate(offsets):
        positions = sample_positions(
            source_indices,
            sps,
            result.timing.phase,
            result.timing.delay,
            result.jitter_ui,
            offset_ui=float(offset),
        )
        raw_samples = sample_waveform(result.waveform, positions)
        samples = apply_fir_samples(raw_samples, result.ffe)[history:]
        measured[i] = _measured_ser(samples, targets, modulation)
        gaussian[i] = _gaussian_ser(samples, targets, modulation)

    return gaussian, measured


@dataclass
class LinkMetrics:
    """Metrics for one simulated link."""

    target_ser: float
    offsets: np.ndarray
    gaussian_ser: np.ndarray
    measured_ser_profile: np.ndarray
    measured_ser: float
    measured_ser_dfe: float | None
    gaussian_ser_center: float
    eye_height: float
    eye_width: float


def evaluate_link(
    result: LinkResult,
    target_ser: float = 1e-12,
    n_offsets: int = 201,
) -> LinkMetrics:
    """Measure symbol error rates and a timing bathtub for ``result``.

    The FFE-prefixed eye height and measured error rate are evaluated at the
    nominal sampling phase.  If DFE taps are present, a separate measured
    error rate after decision-directed DFE is reported.  The bathtub itself is
    computed after the FFE (DFE is not included) and uses a per-level Gaussian
    fit to extrapolate below the Monte-Carlo floor.
    """

    if not 0 < target_ser < 1:
        raise ValueError("target_ser must be between 0 and 1")
    if int(n_offsets) != n_offsets or n_offsets < 3:
        raise ValueError("n_offsets must be an integer of at least 3")
    if n_offsets % 2 == 0:
        n_offsets += 1

    modulation = result.config.modulation
    nominal = result.samples_eq[result.eval_start : result.eval_stop]
    targets = result.symbols[
        result.eval_start - result.ffe_delay : result.eval_stop - result.ffe_delay
    ]
    measured = _measured_ser(nominal, targets, modulation)
    eye_height = _eye_height(nominal, targets, modulation)

    measured_dfe: float | None = None
    if result.dfe.size > 0:
        _, decisions = apply_dfe_decision_directed(
            result.samples_eq,
            result.symbols,
            modulation,
            result.ffe_delay,
            result.dfe,
            result.eval_start,
            result.eval_stop,
        )
        measured_dfe = _measured_ser(decisions, targets, modulation)

    offsets = np.linspace(-0.5, 0.5, n_offsets)
    gaussian, measured_profile = _bathtub_curves(result, offsets)
    gaussian_center = float(gaussian[int(np.argmin(np.abs(offsets)))])
    eye_width = _eye_width(offsets, gaussian, target_ser)

    return LinkMetrics(
        target_ser=target_ser,
        offsets=offsets,
        gaussian_ser=gaussian,
        measured_ser_profile=measured_profile,
        measured_ser=measured,
        measured_ser_dfe=measured_dfe,
        gaussian_ser_center=gaussian_center,
        eye_height=eye_height,
        eye_width=eye_width,
    )
