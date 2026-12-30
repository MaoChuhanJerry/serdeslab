"""Build the dataset used by the static interactive lab."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .labels import equalization_label, scenario_line, scenario_title
from .link import LinkConfig, simulate
from .metrics import evaluate_link
from .patterns import LEVELS, THRESHOLDS
from .sampling import eye_traces


@dataclass(frozen=True)
class LabStage:
    """One equalization stage in the lab dataset."""

    id: str
    label: str
    color: str
    config: LinkConfig


def build_lab_dataset(
    stages: Sequence[LabStage],
    *,
    scenario: LinkConfig,
    target_ser: float = 1e-12,
    n_offsets: int = 201,
    n_traces: int = 1000,
    trace_points: int = 65,
    round_digits: int = 3,
) -> dict:
    """Simulate each stage and return a JSON-serialisable dataset.

    The eye traces are folded around the recovered sampling instant, the same
    way the PNG figures do it.  Array values are rounded for a smaller web
    payload; the metrics stay as full floats.
    """

    stages = list(stages)
    if not stages:
        raise ValueError("at least one lab stage is required")
    if len({stage.id for stage in stages}) != len(stages):
        raise ValueError("stage ids must be unique")
    if trace_points < 2:
        raise ValueError("trace_points must be at least 2")
    if n_traces < 1:
        raise ValueError("n_traces must be at least 1")

    shared_fields = (
        "modulation",
        "baud",
        "n_symbols",
        "sps",
        "prbs_order",
        "channel_bw",
        "channel_order",
        "snr_db",
        "training_fraction",
        "seed",
        "margin",
        "rj_ui",
        "dj_ui",
        "dj_freq",
    )
    for stage in stages:
        for field in shared_fields:
            if getattr(stage.config, field) != getattr(scenario, field):
                raise ValueError(
                    f"stage {stage.id!r} differs from the scenario in {field}"
                )

    x_ui = np.linspace(-0.5, 0.5, trace_points)
    stage_rows: list[dict] = []
    train_symbols: int | None = None
    eval_symbols: int | None = None

    for stage in stages:
        result = simulate(stage.config)
        metrics = evaluate_link(
            result, target_ser=target_ser, n_offsets=n_offsets
        )
        indices = np.linspace(
            result.eval_start,
            result.eval_stop - 1,
            min(n_traces, result.eval_stop - result.eval_start),
            dtype=int,
        )
        _, traces = eye_traces(
            result.waveform_eq,
            stage.config.sps,
            result.timing.phase,
            result.timing.delay,
            result.jitter_ui,
            indices,
            x_ui=x_ui,
        )

        if train_symbols is None:
            train_symbols = result.train_stop - result.train_start
            eval_symbols = result.eval_stop - result.eval_start

        stage_rows.append(
            {
                "id": stage.id,
                "label": stage.label,
                "color": stage.color,
                "equalization": equalization_label(
                    stage.config, include_dfe=True
                ),
                "config": {
                    "ctle_db": stage.config.ctle_db,
                    "ctle_zero": stage.config.ctle_zero,
                    "ffe_taps": stage.config.ffe_taps,
                    "ffe_delay": result.ffe_delay,
                    "dfe_taps": stage.config.dfe_taps,
                },
                "metrics": {
                    "measured_ser": metrics.measured_ser,
                    "measured_ser_dfe": metrics.measured_ser_dfe,
                    "gaussian_ser_center": metrics.gaussian_ser_center,
                    "eye_height": metrics.eye_height,
                    "eye_width": metrics.eye_width,
                    "target_ser": metrics.target_ser,
                },
                "traces": np.round(traces, round_digits).tolist(),
                "bathtub": {
                    "offsets": metrics.offsets.tolist(),
                    "gaussian": metrics.gaussian_ser.tolist(),
                    "measured": metrics.measured_ser_profile.tolist(),
                },
            }
        )

    return {
        "schema_version": 1,
        "scenario": {
            "title": scenario_title(scenario),
            "modulation": scenario.modulation,
            "baud": scenario.baud,
            "n_symbols": scenario.n_symbols,
            "sps": scenario.sps,
            "prbs_order": scenario.prbs_order,
            "channel_bw": scenario.channel_bw,
            "channel_order": scenario.channel_order,
            "snr_db": scenario.snr_db,
            "target_ser": target_ser,
            "train_symbols": train_symbols,
            "eval_symbols": eval_symbols,
            "description": scenario_line(scenario),
        },
        "x_ui": x_ui.tolist(),
        "levels": LEVELS[scenario.modulation].tolist(),
        "thresholds": THRESHOLDS[scenario.modulation].tolist(),
        "stages": stage_rows,
    }


def write_lab_dataset(
    dataset: dict,
    path: str | Path,
    *,
    indent: int | None = None,
) -> Path:
    """Write a lab dataset to JSON, rejecting NaNs."""

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(dataset, handle, allow_nan=False, separators=(",", ":"), indent=indent)
        handle.write("\n")
    return output
