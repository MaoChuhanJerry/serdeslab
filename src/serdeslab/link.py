"""End-to-end serial-link simulation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .channel import apply_filter, butterworth_response, ctle_response
from .equalizers import (
    apply_fir_samples,
    apply_fir_waveform,
    design_dfe,
    design_ffe,
)
from .patterns import BITS_PER_SYMBOL, PRBS_TAPS, prbs_symbols
from .sampling import sample_waveform
from .timing import Timing, find_timing


@dataclass(frozen=True)
class LinkConfig:
    """Parameters for one simulated link.

    Frequencies are normalized to the baud rate.  Noise power is defined
    relative to the average transmitted symbol power; the AWGN is added after
    the channel and before the CTLE, so the CTLE amplifies signal and noise
    together.
    """

    modulation: str = "pam4"
    baud: float = 112e9
    n_symbols: int = 20_000
    sps: int = 32
    prbs_order: int = 15

    channel_bw: float = 0.35
    channel_order: int = 2

    snr_db: float | None = 30.0

    tx_ffe_taps: tuple[float, ...] = ()
    ctle_db: float = 6.0
    ctle_zero: float = 0.25

    ffe_taps: int = 7
    ffe_delay: int | None = None
    dfe_taps: int = 0

    rj_ui: float = 0.0
    dj_ui: float = 0.0
    dj_freq: float = 0.002

    training_fraction: float = 0.5
    seed: int = 7
    margin: int = 64


@dataclass
class LinkResult:
    """Everything produced by :func:`simulate` that metrics and plots need."""

    config: LinkConfig
    symbols: np.ndarray
    tx_symbols: np.ndarray
    waveform: np.ndarray
    waveform_eq: np.ndarray
    samples: np.ndarray
    samples_eq: np.ndarray
    timing: Timing
    jitter_ui: np.ndarray
    ffe: np.ndarray
    ffe_delay: int
    dfe: np.ndarray
    train_start: int
    train_stop: int
    eval_start: int
    eval_stop: int
    noise_sigma: float | None


def effective_ffe_delay(config: LinkConfig) -> int:
    """Delay (in symbols) assumed for the FFE target symbol."""

    if config.ffe_taps <= 0:
        return 0
    if config.ffe_delay is not None:
        return int(config.ffe_delay)
    return config.ffe_taps // 2


def _normalized_tx_ffe_taps(config: LinkConfig) -> tuple[float, ...]:
    raw = config.tx_ffe_taps
    if raw is None:
        return ()
    try:
        return tuple(float(value) for value in raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("tx_ffe_taps must be a sequence of finite numbers") from exc


def effective_tx_ffe_delay(config: LinkConfig) -> int:
    """Delay (in symbols) of the transmit FFE main tap."""

    taps = _normalized_tx_ffe_taps(config)
    return len(taps) // 2 if taps else 0


def _validate_config(config: LinkConfig) -> None:
    if config.modulation not in BITS_PER_SYMBOL:
        raise ValueError(
            f"unknown modulation {config.modulation!r}; expected one of {sorted(BITS_PER_SYMBOL)}"
        )
    if config.baud <= 0:
        raise ValueError("baud must be positive")
    if config.n_symbols < 64:
        raise ValueError("n_symbols must be at least 64")
    if config.sps < 4:
        raise ValueError("sps must be at least 4")
    if config.prbs_order not in PRBS_TAPS:
        raise ValueError(
            f"unsupported PRBS order {config.prbs_order}; expected one of {sorted(PRBS_TAPS)}"
        )
    if config.channel_bw <= 0:
        raise ValueError("channel_bw must be positive")
    if int(config.channel_order) != config.channel_order or config.channel_order < 1:
        raise ValueError("channel_order must be a positive integer")
    tx_taps = _normalized_tx_ffe_taps(config)
    if tx_taps:
        if len(tx_taps) > 9:
            raise ValueError("tx_ffe_taps is capped at 9 taps")
        if not np.all(np.isfinite(tx_taps)):
            raise ValueError("tx_ffe_taps must be finite")
        if not any(abs(tap) > 0 for tap in tx_taps):
            raise ValueError("tx_ffe_taps must contain a non-zero tap")
        if tx_taps[len(tx_taps) // 2] <= 0:
            raise ValueError("tx_ffe main tap must be positive")
        if config.margin < len(tx_taps) + 8:
            raise ValueError("margin must be at least len(tx_ffe_taps) + 8 symbols")
    if config.ctle_db < 0:
        raise ValueError("ctle_db must be non-negative")
    if config.ctle_zero <= 0:
        raise ValueError("ctle_zero must be positive")
    if int(config.ffe_taps) != config.ffe_taps or config.ffe_taps < 0:
        raise ValueError("ffe_taps must be a non-negative integer")
    if config.ffe_taps > 64:
        raise ValueError("ffe_taps is capped at 64")
    delay = effective_ffe_delay(config)
    if delay < 0:
        raise ValueError("ffe_delay must be non-negative")
    if int(config.dfe_taps) != config.dfe_taps or config.dfe_taps < 0:
        raise ValueError("dfe_taps must be a non-negative integer")
    if config.dfe_taps > 32:
        raise ValueError("dfe_taps is capped at 32")
    if config.rj_ui < 0 or config.dj_ui < 0:
        raise ValueError("jitter amplitudes must be non-negative")
    if config.dj_freq <= 0:
        raise ValueError("dj_freq must be positive")
    if not 0 < config.training_fraction < 1:
        raise ValueError("training_fraction must be between 0 and 1")
    if config.seed < 0:
        raise ValueError("seed must be non-negative")
    if not np.isfinite(config.baud) or not np.isfinite(config.channel_bw):
        raise ValueError("baud and channel_bw must be finite")

    if config.margin < 8:
        raise ValueError("margin must be at least 8 symbols")
    if config.margin < config.ffe_taps:
        raise ValueError("margin must be at least ffe_taps symbols")
    if config.margin < delay + config.dfe_taps:
        raise ValueError("margin must be at least ffe_delay + dfe_taps symbols")

    total = config.n_symbols + 2 * config.margin
    n_train = int(config.n_symbols * config.training_fraction)
    if n_train < max(32, config.ffe_taps + config.dfe_taps + 2):
        raise ValueError(
            "training span is too short; increase n_symbols or training_fraction"
        )
    if config.n_symbols - n_train < 32:
        raise ValueError("evaluation span is too short; increase n_symbols")
    if total - config.margin < n_train + 32:
        raise ValueError("evaluation span is too short; increase n_symbols")


def _timing_delay_range(config: LinkConfig) -> range:
    # The filter group delay scales roughly as 1 / bandwidth.  Search a
    # generous window, add the transmit FFE delay, and stay inside the
    # zero-margin padding.
    max_delay = max(12, int(np.ceil(3.0 / config.channel_bw)))
    max_delay += effective_tx_ffe_delay(config)
    max_delay = min(max_delay, config.margin - 2)
    return range(-4, max_delay + 1)


def simulate(config: LinkConfig) -> LinkResult:
    """Simulate a transmitter, channel, timing recovery, FFE and optional DFE.

    The first ``training_fraction`` of the payload symbols is used to train the
    equalizers, and the remaining symbols are reserved for evaluation.
    """

    _validate_config(config)
    modulation = config.modulation
    sps = int(config.sps)
    margin = int(config.margin)
    total_symbols = config.n_symbols + 2 * margin

    symbols = prbs_symbols(
        total_symbols, modulation=modulation, prbs_order=config.prbs_order
    )

    # Transmitter: an optional symbol-spaced FFE, with the main tap at
    # ``len(taps) // 2``.  The causal FIR leaves its group delay in the
    # waveform; timing recovery searches for it.
    tx_taps = _normalized_tx_ffe_taps(config)
    if tx_taps:
        tx_symbols = np.convolve(
            symbols, np.asarray(tx_taps, dtype=float), mode="full"
        )[:total_symbols]
    else:
        tx_symbols = symbols

    # Transmitter: rectangular pulses at ``sps`` samples per symbol.
    waveform = np.repeat(tx_symbols, sps).astype(float)

    # Channel: second-order (by default) Butterworth low-pass.
    waveform = apply_filter(
        waveform,
        sps,
        lambda f: butterworth_response(f, config.channel_bw, config.channel_order),
    )

    # Receiver noise: AWGN added after the channel, before the CTLE.
    noise_sigma: float | None = None
    if config.snr_db is not None:
        signal_power = float(np.mean(tx_symbols**2))
        noise_sigma = float(np.sqrt(signal_power) / 10.0 ** (config.snr_db / 20.0))
        noise_rng = np.random.default_rng(config.seed)
        waveform = waveform + noise_sigma * noise_rng.standard_normal(waveform.size)

    if config.ctle_db > 0:
        waveform = apply_filter(
            waveform,
            sps,
            lambda f: ctle_response(f, config.ctle_zero, config.ctle_db),
        )

    # Clock jitter, in UI, indexed by transmitted symbol.
    jitter_rng = np.random.default_rng(config.seed + 1)
    jitter = np.zeros(total_symbols, dtype=float)
    if config.rj_ui > 0:
        jitter += config.rj_ui * jitter_rng.standard_normal(total_symbols)
    if config.dj_ui > 0:
        cycle = np.arange(total_symbols, dtype=float)
        jitter += config.dj_ui * np.sin(2.0 * np.pi * config.dj_freq * cycle)

    train_start = margin
    n_train = int(config.n_symbols * config.training_fraction)
    train_stop = train_start + n_train
    eval_start = train_stop
    eval_stop = margin + config.n_symbols

    # Timing recovery uses the first training symbols, which are known.
    align_stop = min(train_stop, train_start + 4096)
    align_indices = np.arange(train_start, align_stop)
    timing = find_timing(
        waveform,
        symbols,
        sps,
        align_indices,
        delay_range=_timing_delay_range(config),
    )

    # Take nominal samples (with clock jitter) for all symbols.
    all_indices = np.arange(total_symbols)
    positions = (all_indices + timing.delay + jitter) * sps + timing.phase
    samples = sample_waveform(waveform, positions)

    # Receiver FFE, trained by least squares on the known training prefix.
    ffe_delay = effective_ffe_delay(config)
    if config.ffe_taps > 0:
        ffe = design_ffe(
            samples,
            symbols,
            taps=config.ffe_taps,
            delay=ffe_delay,
            start=train_start,
            stop=train_stop,
        )
        waveform_eq = apply_fir_waveform(waveform, ffe, sps)
        samples_eq = apply_fir_samples(samples, ffe)
    else:
        ffe = np.ones(1, dtype=float)
        ffe_delay = 0
        waveform_eq = waveform
        samples_eq = samples

    # Optional DFE coefficients; the actual decision-directed run happens in
    # the metrics pass so the raw FFE samples remain available for plotting.
    if config.dfe_taps > 0:
        dfe = design_dfe(
            samples_eq,
            symbols,
            delay=ffe_delay,
            taps=config.dfe_taps,
            start=train_start,
            stop=train_stop,
        )
    else:
        dfe = np.empty(0, dtype=float)

    return LinkResult(
        config=config,
        symbols=symbols,
        tx_symbols=tx_symbols,
        waveform=waveform,
        waveform_eq=waveform_eq,
        samples=samples,
        samples_eq=samples_eq,
        timing=timing,
        jitter_ui=jitter,
        ffe=ffe,
        ffe_delay=ffe_delay,
        dfe=dfe,
        train_start=train_start,
        train_stop=train_stop,
        eval_start=eval_start,
        eval_stop=eval_stop,
        noise_sigma=noise_sigma,
    )
