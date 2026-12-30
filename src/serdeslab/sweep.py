"""Small parameter sweeps over continuous link settings."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .link import LinkConfig, simulate
from .metrics import LinkMetrics, evaluate_link

# Continuous LinkConfig fields that make sense on a sweep axis.
SWEEP_FIELDS: dict[str, tuple[float | None, float | None]] = {
    "channel_bw": (0.0, None),
    "snr_db": (None, None),
    "ctle_db": (0.0, None),
    "ctle_zero": (0.0, None),
    "baud": (0.0, None),
    "rj_ui": (0.0, None),
    "dj_ui": (0.0, None),
}

_CSV_METRICS = (
    "measured_ser",
    "measured_ser_dfe",
    "gaussian_ser_center",
    "eye_height",
    "eye_width",
)


@dataclass
class SweepResult:
    """The results of a two-dimensional sweep.

    Array fields have shape ``(len(y_values), len(x_values))``.  Axis values
    are in the units of the swept ``LinkConfig`` fields (for the CLI, ``x`` is
    usually channel bandwidth and ``y`` is SNR).
    """

    x_param: str
    y_param: str
    x_values: np.ndarray
    y_values: np.ndarray
    target_ser: float
    measured_ser: np.ndarray
    measured_ser_dfe: np.ndarray
    gaussian_ser_center: np.ndarray
    eye_height: np.ndarray
    eye_width: np.ndarray

    def metric_array(self, metric: str) -> np.ndarray:
        """Return one of the measured arrays by name.

        ``gaussian_ser`` is accepted as an alias for ``gaussian_ser_center``.
        """

        aliases = {
            "measured_ser": "measured_ser",
            "measured_ser_dfe": "measured_ser_dfe",
            "gaussian_ser": "gaussian_ser_center",
            "gaussian_ser_center": "gaussian_ser_center",
            "eye_height": "eye_height",
            "eye_width": "eye_width",
        }
        try:
            name = aliases[metric]
        except KeyError as exc:
            raise ValueError(
                f"unknown sweep metric {metric!r}; expected one of {sorted(aliases)}"
            ) from exc
        return getattr(self, name)

    def records(self) -> list[dict[str, float | None]]:
        """Flatten the grid into rows suitable for CSV output."""

        rows: list[dict[str, float | None]] = []
        for iy, y in enumerate(self.y_values):
            for ix, x in enumerate(self.x_values):
                row: dict[str, float | None] = {
                    self.x_param: float(x),
                    self.y_param: float(y),
                    "target_ser": float(self.target_ser),
                }
                for metric in _CSV_METRICS:
                    value = float(getattr(self, metric)[iy, ix])
                    row[metric] = value if np.isfinite(value) else None
                rows.append(row)
        return rows

    def write_csv(self, path: str | Path) -> Path:
        """Write the sweep grid as a long-form CSV file."""

        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        headers = [self.x_param, self.y_param, "target_ser", *_CSV_METRICS]
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            for row in self.records():
                writer.writerow(
                    {
                        key: "" if value is None else f"{value:.12g}"
                        for key, value in row.items()
                    }
                )
        return output


def _validate_param(param: str) -> None:
    if param not in SWEEP_FIELDS:
        raise ValueError(
            f"cannot sweep {param!r}; expected one of {sorted(SWEEP_FIELDS)}"
        )


def _validate_axis(param: str, values: Sequence[float]) -> np.ndarray:
    axis = np.asarray(list(values), dtype=float)
    if axis.ndim != 1 or axis.size == 0:
        raise ValueError("sweep axes need at least one value")
    if not np.all(np.isfinite(axis)):
        raise ValueError("sweep values must be finite")
    axis = np.unique(axis)  # sorted, duplicates removed
    lower, upper = SWEEP_FIELDS[param]
    if lower is not None and np.any(axis < lower):
        raise ValueError(f"{param} values must be >= {lower:g}")
    if upper is not None and np.any(axis > upper):
        raise ValueError(f"{param} values must be <= {upper:g}")
    return axis


def sweep_link(
    config: LinkConfig,
    *,
    x_param: str = "channel_bw",
    x_values: Sequence[float] = (0.20, 0.25, 0.30, 0.35, 0.40),
    y_param: str = "snr_db",
    y_values: Sequence[float] = (20.0, 24.0, 28.0, 32.0),
    target_ser: float = 1e-6,
    n_offsets: int = 61,
) -> SweepResult:
    """Simulate a grid of link configurations and return metric arrays.

    Each grid point replaces ``x_param`` and ``y_param`` in ``config`` with
    the corresponding axis value.  For example::

        result = sweep_link(
            LinkConfig(),
            x_param="channel_bw",
            x_values=[0.25, 0.30, 0.35],
            y_param="snr_db",
            y_values=[20, 24, 28],
        )
        ser = result.metric_array("gaussian_ser")

    The sweep is sequential; a grid of N points runs N full simulations and
    evaluations.
    """

    _validate_param(x_param)
    _validate_param(y_param)
    if x_param == y_param:
        raise ValueError("x_param and y_param must be different")

    x_axis = _validate_axis(x_param, x_values)
    y_axis = _validate_axis(y_param, y_values)
    shape = (y_axis.size, x_axis.size)
    arrays = {metric: np.empty(shape, dtype=float) for metric in _CSV_METRICS}

    for iy, y in enumerate(y_axis):
        for ix, x in enumerate(x_axis):
            point = replace(config, **{x_param: float(x), y_param: float(y)})
            result = simulate(point)
            metrics: LinkMetrics = evaluate_link(
                result, target_ser=target_ser, n_offsets=n_offsets
            )
            arrays["measured_ser"][iy, ix] = metrics.measured_ser
            dfe_ser = metrics.measured_ser_dfe
            arrays["measured_ser_dfe"][iy, ix] = np.nan if dfe_ser is None else dfe_ser
            arrays["gaussian_ser_center"][iy, ix] = metrics.gaussian_ser_center
            arrays["eye_height"][iy, ix] = metrics.eye_height
            arrays["eye_width"][iy, ix] = metrics.eye_width

    return SweepResult(
        x_param=x_param,
        y_param=y_param,
        x_values=x_axis,
        y_values=y_axis,
        target_ser=float(target_ser),
        measured_ser=arrays["measured_ser"],
        measured_ser_dfe=arrays["measured_ser_dfe"],
        gaussian_ser_center=arrays["gaussian_ser_center"],
        eye_height=arrays["eye_height"],
        eye_width=arrays["eye_width"],
    )
