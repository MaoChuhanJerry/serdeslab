"""Search CTLE peaking and FFE length for a target symbol error rate."""

from __future__ import annotations

import csv
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .link import LinkConfig, simulate
from .metrics import evaluate_link

DEFAULT_CTLE_VALUES = (0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0)
DEFAULT_FFE_TAPS = (0, 1, 2, 3, 4, 5, 6, 7)

_CSV_METRICS = (
    "measured_ser",
    "gaussian_ser_center",
    "eye_height",
    "eye_width",
)
_CSV_HEADERS = (
    "ctle_db",
    "ffe_taps",
    "target_ser",
    *_CSV_METRICS,
    "passes",
    "frontier",
)


@dataclass(frozen=True)
class DesignPoint:
    """One CTLE/FFE candidate and its link metrics."""

    ctle_db: float
    ffe_taps: int
    measured_ser: float
    gaussian_ser_center: float
    eye_height: float
    eye_width: float
    passes: bool


@dataclass
class DesignResult:
    """A grid of CTLE/FFE candidates for one link and target.

    Arrays have shape ``(len(ffe_taps), len(ctle_values))``: rows are FFE tap
    counts and columns are CTLE peaking values.  A candidate passes when both
    its measured SER and its Gaussian-fit SER are at or below the target.  A
    passing candidate is on the Pareto frontier when no other passing
    candidate uses no more CTLE peaking and no more FFE taps, with at least one
    strictly lower.  The frontier is over those two cost axes only; it does
    not rank the SER or margin of passing points.
    """

    target_ser: float
    ctle_values: np.ndarray
    ffe_taps: np.ndarray
    measured_ser: np.ndarray
    gaussian_ser_center: np.ndarray
    eye_height: np.ndarray
    eye_width: np.ndarray

    @property
    def passes(self) -> np.ndarray:
        """Boolean grid: measured and Gaussian SER are both within target."""

        return (
            np.isfinite(self.measured_ser)
            & np.isfinite(self.gaussian_ser_center)
            & (self.measured_ser <= self.target_ser)
            & (self.gaussian_ser_center <= self.target_ser)
        )

    @property
    def passing_count(self) -> int:
        return int(self.passes.sum())

    def point(self, ffe_index: int, ctle_index: int) -> DesignPoint:
        """Return one candidate by grid index."""

        return DesignPoint(
            ctle_db=float(self.ctle_values[ctle_index]),
            ffe_taps=int(self.ffe_taps[ffe_index]),
            measured_ser=float(self.measured_ser[ffe_index, ctle_index]),
            gaussian_ser_center=float(
                self.gaussian_ser_center[ffe_index, ctle_index]
            ),
            eye_height=float(self.eye_height[ffe_index, ctle_index]),
            eye_width=float(self.eye_width[ffe_index, ctle_index]),
            passes=bool(self.passes[ffe_index, ctle_index]),
        )

    @property
    def points(self) -> list[DesignPoint]:
        """All candidates, ordered by FFE taps then CTLE peaking."""

        return [
            self.point(ffe_index, ctle_index)
            for ffe_index in range(self.ffe_taps.size)
            for ctle_index in range(self.ctle_values.size)
        ]

    @property
    def frontier(self) -> list[DesignPoint]:
        """Passing candidates that no other passing candidate dominates."""

        passing = [
            (ffe_index, ctle_index)
            for ffe_index in range(self.ffe_taps.size)
            for ctle_index in range(self.ctle_values.size)
            if self.passes[ffe_index, ctle_index]
        ]
        frontier: list[DesignPoint] = []
        for ffe_index, ctle_index in passing:
            ctle = float(self.ctle_values[ctle_index])
            taps = int(self.ffe_taps[ffe_index])
            dominated = False
            for other_ffe, other_ctle_idx in passing:
                other_taps = int(self.ffe_taps[other_ffe])
                other_ctle = float(self.ctle_values[other_ctle_idx])
                if (
                    other_ctle <= ctle
                    and other_taps <= taps
                    and (other_ctle < ctle or other_taps < taps)
                ):
                    dominated = True
                    break
            if not dominated:
                frontier.append(self.point(ffe_index, ctle_index))
        frontier.sort(key=lambda point: (point.ffe_taps, point.ctle_db))
        return frontier

    def records(self) -> list[dict[str, float | int | bool]]:
        """Flatten the candidate grid into rows for CSV or JSON output."""

        frontier_keys = {
            (point.ctle_db, point.ffe_taps) for point in self.frontier
        }
        rows: list[dict[str, float | int | bool]] = []
        for ffe_index in range(self.ffe_taps.size):
            for ctle_index in range(self.ctle_values.size):
                point = self.point(ffe_index, ctle_index)
                row: dict[str, float | int | bool] = {
                    "ctle_db": point.ctle_db,
                    "ffe_taps": point.ffe_taps,
                    "target_ser": float(self.target_ser),
                }
                for metric in _CSV_METRICS:
                    row[metric] = float(getattr(point, metric))
                row["passes"] = point.passes
                row["frontier"] = (
                    point.ctle_db,
                    point.ffe_taps,
                ) in frontier_keys
                rows.append(row)
        return rows

    def write_csv(self, path: str | Path) -> Path:
        """Write every candidate and its pass state as a CSV file."""

        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(_CSV_HEADERS))
            writer.writeheader()
            for row in self.records():
                writer.writerow(
                    {
                        key: (
                            ("true" if value else "false")
                            if key in {"passes", "frontier"}
                            else f"{value:.12g}"
                        )
                        for key, value in row.items()
                    }
                )
        return output


def _validate_ctle_values(values: Sequence[float]) -> np.ndarray:
    axis = np.asarray(list(values), dtype=float)
    if axis.ndim != 1:
        raise ValueError("ctle_values must be one-dimensional")
    if axis.size == 0:
        raise ValueError("ctle_values needs at least one value")
    if not np.all(np.isfinite(axis)):
        raise ValueError("ctle_values must be finite")
    if np.any(axis < 0):
        raise ValueError("ctle_values must be non-negative")
    return np.unique(axis)


def _validate_ffe_taps(values: Sequence[int]) -> np.ndarray:
    raw = np.asarray(list(values), dtype=float)
    if raw.ndim != 1:
        raise ValueError("ffe_taps must be one-dimensional")
    if raw.size == 0:
        raise ValueError("ffe_taps needs at least one value")
    if not np.all(np.isfinite(raw)):
        raise ValueError("ffe_taps must be finite")
    if np.any(raw < 0) or np.any(raw > 64):
        raise ValueError("ffe_taps must be integers between 0 and 64")
    if np.any(np.abs(raw - np.round(raw)) > 1e-9):
        raise ValueError("ffe_taps must contain integers")
    return np.unique(raw.astype(int))


def design_link(
    config: LinkConfig,
    *,
    target_ser: float = 1e-12,
    ctle_values: Sequence[float] = DEFAULT_CTLE_VALUES,
    ffe_taps: Sequence[int] = DEFAULT_FFE_TAPS,
    n_offsets: int = 61,
    progress: Callable[[int, int], None] | None = None,
) -> DesignResult:
    """Search a CTLE/FFE grid for configurations that meet a target SER.

    The search holds the rest of ``config`` fixed and replaces only CTLE
    peaking and FFE tap count.  DFE is not part of this search, so
    ``config.dfe_taps`` must be zero.  Both axes are sorted and deduplicated
    before the search.  A candidate passes when both measured SER and
    Gaussian-fit SER are at or below ``target_ser``.  The returned
    :class:`DesignResult` exposes the arrays, the Pareto frontier over
    ``(ctle_db, ffe_taps)``, and CSV output.

    The grid is sequential; ``progress`` is called as
    ``progress(completed, total)`` after each candidate.
    """

    if config.dfe_taps:
        raise ValueError(
            "design search covers CTLE peaking and FFE length only; "
            "set dfe_taps=0"
        )
    if not 0 < target_ser < 1:
        raise ValueError("target_ser must be between 0 and 1")

    ctle_axis = _validate_ctle_values(ctle_values)
    ffe_axis = _validate_ffe_taps(ffe_taps)
    shape = (ffe_axis.size, ctle_axis.size)
    arrays = {metric: np.empty(shape, dtype=float) for metric in _CSV_METRICS}
    total = int(ffe_axis.size * ctle_axis.size)
    completed = 0

    for ffe_index, taps in enumerate(ffe_axis):
        for ctle_index, ctle in enumerate(ctle_axis):
            candidate = replace(
                config,
                ctle_db=float(ctle),
                ffe_taps=int(taps),
                dfe_taps=0,
            )
            result = simulate(candidate)
            metrics = evaluate_link(
                result, target_ser=float(target_ser), n_offsets=n_offsets
            )
            for metric in _CSV_METRICS:
                arrays[metric][ffe_index, ctle_index] = float(
                    getattr(metrics, metric)
                )
            completed += 1
            if progress is not None:
                progress(completed, total)

    return DesignResult(
        target_ser=float(target_ser),
        ctle_values=ctle_axis,
        ffe_taps=ffe_axis,
        measured_ser=arrays["measured_ser"],
        gaussian_ser_center=arrays["gaussian_ser_center"],
        eye_height=arrays["eye_height"],
        eye_width=arrays["eye_width"],
    )
