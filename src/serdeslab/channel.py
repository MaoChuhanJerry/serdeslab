"""Band-limited channel and CTLE frequency responses.

All frequencies are expressed in cycles per baud (i.e. normalized to the
symbol rate), which keeps the model independent of the actual line rate.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np


def butterworth_response(
    freq_baud: np.ndarray | float,
    fc_baud: float = 0.30,
    order: int = 2,
) -> np.ndarray:
    """Complex low-pass response of a Butterworth channel.

    Parameters
    ----------
    freq_baud:
        Frequency in cycles per baud.  ``0.5`` is the Nyquist frequency.
    fc_baud:
        The -3 dB bandwidth, also in cycles per baud.
    order:
        Filter order (>= 1).  The default second-order roll-off is a simple
        stand-in for a lossy high-speed channel.
    """

    if fc_baud <= 0:
        raise ValueError("fc_baud must be positive")
    if int(order) != order or order < 1:
        raise ValueError("order must be a positive integer")

    f = np.asarray(freq_baud, dtype=float)
    s = 1j * f / float(fc_baud)

    response = np.ones(s.shape, dtype=complex)
    for k in range(int(order)):
        # Left-half-plane Butterworth poles for H(s) = 1 / prod(s - p_k).
        theta = np.pi * (2 * k + int(order) + 1) / (2 * int(order))
        response = response / (s - np.exp(1j * theta))
    return response


def ctle_response(
    freq_baud: np.ndarray | float,
    zero_baud: float = 0.25,
    peaking_db: float = 6.0,
) -> np.ndarray:
    """Complex response of a one-zero, one-pole continuous-time equalizer.

    H(f) = (1 + j f / fz) / (1 + j f / fp), with fp / fz chosen so the
    high-frequency boost is ``peaking_db`` relative to DC.  DC gain is 1.
    """

    if zero_baud <= 0:
        raise ValueError("zero_baud must be positive")
    if peaking_db < 0:
        raise ValueError("peaking_db must be non-negative")

    f = np.asarray(freq_baud, dtype=float)
    ratio = 10.0 ** (float(peaking_db) / 20.0)
    pole_baud = zero_baud * ratio
    s = 1j * f
    return (1.0 + s / zero_baud) / (1.0 + s / pole_baud)


def apply_filter(
    signal: np.ndarray,
    sps: int,
    response: Callable[[np.ndarray], np.ndarray],
) -> np.ndarray:
    """Apply a frequency-domain response to an oversampled real waveform.

    The linear convolution is computed with a zero-padded FFT and the causal
    filter delay is left in the output.  ``response`` receives frequencies in
    cycles per baud and must return the complex transfer function.
    """

    x = np.asarray(signal, dtype=float)
    if x.ndim != 1:
        raise ValueError("signal must be one-dimensional")
    if x.size == 0:
        return x.copy()
    if sps <= 0:
        raise ValueError("sps must be positive")

    # At least 2x zero padding keeps the circular convolution linear for the
    # decaying filter responses used here.
    n_fft = 1 << int(np.ceil(np.log2(max(64, 2 * x.size))))
    spectrum = np.fft.rfft(x, n=n_fft)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / float(sps))
    h = np.asarray(response(freqs), dtype=complex)
    if h.shape != freqs.shape:
        h = np.broadcast_to(h, freqs.shape)
    y = np.fft.irfft(spectrum * h, n=n_fft)
    return y[: x.size]
