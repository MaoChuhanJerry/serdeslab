"""PRBS test patterns and NRZ / PAM4 symbol helpers.

The simulator only needs a tiny, dependency-free pattern generator, so the
PRBS sequences here are plain maximal-length LFSR recurrences rather than a
library of standards-defined patterns.
"""

from __future__ import annotations

import numpy as np

# Primitive polynomials: a sequence of order N follows
# b[i] = b[i - a] XOR b[i - b].
PRBS_TAPS: dict[int, tuple[int, int]] = {
    7: (7, 6),
    9: (9, 5),
    11: (11, 9),
    15: (15, 14),
    23: (23, 18),
    31: (31, 28),
}

BITS_PER_SYMBOL: dict[str, int] = {"nrz": 1, "pam4": 2}

# PAM4 levels are Gray coded: 00 -> -3, 01 -> -1, 11 -> +1, 10 -> +3.
LEVELS: dict[str, np.ndarray] = {
    "nrz": np.array([-1.0, 1.0]),
    "pam4": np.array([-3.0, -1.0, 1.0, 3.0]),
}

THRESHOLDS: dict[str, np.ndarray] = {
    "nrz": np.array([0.0]),
    "pam4": np.array([-2.0, 0.0, 2.0]),
}

# Indexed by the integer value of the two input bits (b0, b1).
_PAM4_LEVEL_FOR_BITS = np.array([-3.0, -1.0, 3.0, 1.0])


def _check_modulation(modulation: str) -> None:
    if modulation not in BITS_PER_SYMBOL:
        raise ValueError(
            f"unknown modulation {modulation!r}; expected one of {sorted(BITS_PER_SYMBOL)}"
        )


def prbs_bits(order: int = 15, n: int = 1024) -> np.ndarray:
    """Return ``n`` bits from a PRBS-``order`` sequence.

    The registers start in the all-ones state.  A request longer than the
    sequence period simply continues the recurrence (the pattern repeats).
    """

    if order not in PRBS_TAPS:
        raise ValueError(
            f"unsupported PRBS order {order}; expected one of {sorted(PRBS_TAPS)}"
        )
    if n < 0:
        raise ValueError("n must be non-negative")

    a, b = PRBS_TAPS[order]
    bits = np.ones(order + n, dtype=np.uint8)
    for i in range(order, order + n):
        bits[i] = bits[i - a] ^ bits[i - b]
    return bits[order:].copy()


def prbs_symbols(
    n_symbols: int,
    modulation: str = "pam4",
    prbs_order: int = 15,
) -> np.ndarray:
    """Generate ``n_symbols`` NRZ or Gray-coded PAM4 symbols from a PRBS."""

    _check_modulation(modulation)
    if n_symbols < 0:
        raise ValueError("n_symbols must be non-negative")

    n_bits = n_symbols * BITS_PER_SYMBOL[modulation]
    bits = prbs_bits(prbs_order, n_bits)
    return map_symbols(bits, modulation)


def map_symbols(bits: np.ndarray, modulation: str = "pam4") -> np.ndarray:
    """Map groups of bits to NRZ or Gray-coded PAM4 symbol levels."""

    _check_modulation(modulation)
    bits = np.asarray(bits, dtype=np.uint8)
    if bits.ndim != 1:
        raise ValueError("bits must be one-dimensional")
    if not np.all((bits == 0) | (bits == 1)):
        raise ValueError("bits must contain only 0 and 1")

    if modulation == "nrz":
        return 2.0 * bits.astype(float) - 1.0

    if bits.size % 2:
        raise ValueError("PAM4 needs an even number of bits")
    pairs = bits.reshape(-1, 2)
    codes = pairs[:, 0] * 2 + pairs[:, 1]
    return _PAM4_LEVEL_FOR_BITS[codes].astype(float)


def slice_index(values: np.ndarray, modulation: str = "pam4") -> np.ndarray:
    """Slicer: convert amplitudes to level indices (0 ... number of levels - 1)."""

    _check_modulation(modulation)
    values = np.asarray(values, dtype=float)
    return np.digitize(values, THRESHOLDS[modulation])


def slice_symbols(
    values: np.ndarray, modulation: str = "pam4"
) -> tuple[np.ndarray, np.ndarray]:
    """Slice amplitudes to the nearest ideal level; return (levels, indices)."""

    idx = slice_index(values, modulation)
    return LEVELS[modulation][idx], idx
