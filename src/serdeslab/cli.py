"""Command line interface for SerDesLab."""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from typing import Sequence

import numpy as np

from . import __version__
from .design import DEFAULT_CTLE_VALUES, DEFAULT_FFE_TAPS, design_link
from .labels import (
    equalization_label,
    format_baud,
    format_rate,
    scenario_line,
    scenario_title,
)
from .link import LinkConfig, LinkResult, simulate
from .metrics import LinkMetrics, evaluate_link
from .patterns import PRBS_TAPS
from .sweep import sweep_link

DEFAULT_TARGET_SER = 1e-12
DEFAULT_BATHTUB_POINTS = 201
DEFAULT_DPI = 160

SWEEP_PARAMS = {"bw": "channel_bw", "snr": "snr_db", "ctle": "ctle_db"}
SWEEP_RANGES = {
    "bw": (0.20, 0.40, 5),
    "snr": (20.0, 32.0, 4),
    "ctle": (0.0, 12.0, 4),
}
SWEEP_AXIS_LABELS = {
    "channel_bw": "Channel -3 dB bandwidth / baud",
    "snr_db": "SNR / dB",
    "ctle_db": "CTLE peaking / dB",
}
SWEEP_METRIC_LABELS = {
    "gaussian_ser": "Gaussian SER",
    "measured_ser": "measured SER",
    "eye_width": "eye width",
    "eye_height": "eye height",
}
SWEEP_LOG_METRICS = {"gaussian_ser", "measured_ser"}

EPILOG = """examples:
  serdeslab demo
  serdeslab run --mod pam4 --bw 0.30 --snr 25 --ctle 6 --ffe 7
  serdeslab run --mod pam4 --bw 0.28 --snr 24 --ctle 6 --ffe 7 --dfe 2
  serdeslab run --mod pam4 --no-noise --ctle 0 --ffe 0 --dfe 0
  serdeslab sweep
  serdeslab sweep --x-param bw --x-start 0.20 --x-stop 0.40 --x-points 5 --y-param snr --y-start 20 --y-stop 32 --y-points 4 --metric eye_width
  serdeslab design
  serdeslab design --target-ser 1e-4 --ctle-values 0,2,4,6,8,10,12 --ffe-taps 0,1,2,3,4,5,6,7
"""


def _get_plotting():
    # Only pay the matplotlib import (and force a headless backend) when the
    # user actually asks for plots.
    import matplotlib

    matplotlib.use("Agg")
    from . import plotting

    return plotting


def _add_config_options(
    parser: argparse.ArgumentParser,
    *,
    exclude: set[str] | frozenset[str] = frozenset(),
) -> None:
    defaults = LinkConfig()
    parser.add_argument(
        "--mod",
        choices=("pam4", "nrz"),
        default=defaults.modulation,
        help="modulation (default: pam4)",
    )
    parser.add_argument(
        "--baud",
        type=float,
        default=defaults.baud,
        help="symbol rate in baud (default: 112e9)",
    )
    parser.add_argument(
        "--symbols",
        dest="n_symbols",
        type=int,
        default=defaults.n_symbols,
        help="payload symbols, split into training and evaluation halves",
    )
    parser.add_argument(
        "--sps",
        type=int,
        default=defaults.sps,
        help="simulation samples per symbol/UI",
    )
    parser.add_argument(
        "--prbs",
        type=int,
        choices=tuple(sorted(PRBS_TAPS)),
        default=defaults.prbs_order,
        help="PRBS order",
    )
    parser.add_argument(
        "--bw",
        type=float,
        default=defaults.channel_bw,
        help="channel -3 dB bandwidth as a fraction of baud (0.5 = Nyquist)",
    )
    parser.add_argument(
        "--channel-order",
        type=int,
        default=defaults.channel_order,
        help="Butterworth channel order",
    )
    parser.add_argument(
        "--snr",
        type=float,
        default=defaults.snr_db if defaults.snr_db is not None else 30.0,
        help="Es/N0 in dB, relative to average transmitted symbol power",
    )
    parser.add_argument(
        "--no-noise",
        action="store_true",
        help="disable receiver noise (overrides --snr)",
    )
    parser.add_argument(
        "--tx-ffe",
        default="",
        help=(
            "comma-separated transmitter FFE taps, pre to post "
            "(empty disables; the main tap is the center entry)"
        ),
    )
    if "ctle" not in exclude:
        parser.add_argument(
            "--ctle",
            type=float,
            default=defaults.ctle_db,
            help="CTLE high-frequency peaking in dB (0 disables)",
        )
    parser.add_argument(
        "--ctle-zero",
        type=float,
        default=defaults.ctle_zero,
        help="CTLE zero frequency as a fraction of baud",
    )
    if "ffe" not in exclude:
        parser.add_argument(
            "--ffe",
            dest="ffe_taps",
            type=int,
            default=defaults.ffe_taps,
            help="number of least-squares FFE taps (0 disables)",
        )
    if "ffe-delay" not in exclude:
        parser.add_argument(
            "--ffe-delay",
            type=int,
            default=defaults.ffe_delay,
            help="FFE target-symbol delay in UI (default: taps // 2)",
        )
    if "dfe" not in exclude:
        parser.add_argument(
            "--dfe",
            dest="dfe_taps",
            type=int,
            default=defaults.dfe_taps,
            help="number of decision-feedback taps (0 disables)",
        )
    parser.add_argument(
        "--rj",
        type=float,
        default=defaults.rj_ui,
        help="random clock jitter, rms in UI",
    )
    parser.add_argument(
        "--dj",
        type=float,
        default=defaults.dj_ui,
        help="sinusoidal clock jitter, peak in UI",
    )
    parser.add_argument(
        "--dj-freq",
        type=float,
        default=defaults.dj_freq,
        help="DJ frequency in cycles per UI",
    )
    parser.add_argument(
        "--training-fraction",
        type=float,
        default=defaults.training_fraction,
        help="fraction of payload symbols used for training",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=defaults.seed,
        help="random seed for noise and jitter",
    )
    parser.add_argument(
        "--margin",
        type=int,
        default=defaults.margin,
        help="zero padding symbols at each end of the payload",
    )
    if "target-ser" not in exclude:
        parser.add_argument(
            "--target-ser",
            type=float,
            default=DEFAULT_TARGET_SER,
            help="SER used to quote eye width (default: 1e-12)",
        )
    parser.add_argument(
        "--bathtub-points",
        type=int,
        default=DEFAULT_BATHTUB_POINTS,
        help="number of bathtub sampling offsets",
    )


def _config_from_args(args: argparse.Namespace) -> LinkConfig:
    return LinkConfig(
        modulation=args.mod,
        baud=args.baud,
        n_symbols=args.n_symbols,
        sps=args.sps,
        prbs_order=args.prbs,
        channel_bw=args.bw,
        channel_order=args.channel_order,
        snr_db=None if args.no_noise else args.snr,
        tx_ffe_taps=(
            tuple(_parse_float_list(args.tx_ffe, "--tx-ffe"))
            if args.tx_ffe.strip()
            else ()
        ),
        ctle_db=args.ctle,
        ctle_zero=args.ctle_zero,
        ffe_taps=args.ffe_taps,
        ffe_delay=args.ffe_delay,
        dfe_taps=args.dfe_taps,
        rj_ui=args.rj,
        dj_ui=args.dj,
        dj_freq=args.dj_freq,
        training_fraction=args.training_fraction,
        seed=args.seed,
        margin=args.margin,
    )


def _print_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    columns = len(headers)
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(columns)
    ]
    print("  ".join(headers[i].ljust(widths[i]) for i in range(columns)))
    print("  ".join("-" * widths[i] for i in range(columns)))
    for row in rows:
        print("  ".join(row[i].ljust(widths[i]) for i in range(columns)))


def _print_run_summary(
    config: LinkConfig, result: LinkResult, metrics: LinkMetrics
) -> None:
    print(scenario_title(config))
    print(scenario_line(config))
    print(f"Equalization: {equalization_label(config, include_dfe=True)}")
    print(
        "Timing: "
        f"phase {result.timing.phase}/{config.sps} samples, "
        f"delay {result.timing.delay} symbols"
    )
    if result.noise_sigma is not None:
        print(
            f"Rx noise: sigma {result.noise_sigma:.4g} level units "
            f"(SNR {config.snr_db:g} dB)"
        )
    if config.ffe_taps > 0:
        taps = " ".join(f"{tap:.4g}" for tap in result.ffe)
        print(f"FFE ({config.ffe_taps} taps, delay {result.ffe_delay} UI): {taps}")
    else:
        print("FFE: bypass")
    if result.dfe.size > 0:
        taps = " ".join(f"{tap:.4g}" for tap in result.dfe)
        print(f"DFE ({config.dfe_taps} taps): {taps}")
    print(f"Measured SER (before DFE): {format_rate(metrics.measured_ser)}")
    if metrics.measured_ser_dfe is not None:
        print(f"Measured SER (after DFE): {format_rate(metrics.measured_ser_dfe)}")
    print(f"Gaussian SER at center: {format_rate(metrics.gaussian_ser_center)}")
    print(f"Eye height (3-sigma): {metrics.eye_height:.3f} level units")
    print(
        f"Eye width at SER {format_rate(metrics.target_ser)}: "
        f"{metrics.eye_width:.3f} UI"
    )


def _color_for(config: LinkConfig, plotting) -> str:
    if config.ffe_taps > 0:
        return plotting.EQ_COLOR
    if config.ctle_db > 0:
        return plotting.CTLE_COLOR
    return plotting.RAW_COLOR


def _tag_for(config: LinkConfig) -> str:
    baud = format_baud(config.baud).replace(" ", "").lower()
    return f"{config.modulation}_{baud}"


def command_run(args: argparse.Namespace) -> int:
    config = _config_from_args(args)
    result = simulate(config)
    metrics = evaluate_link(
        result,
        target_ser=args.target_ser,
        n_offsets=args.bathtub_points,
    )
    _print_run_summary(config, result, metrics)

    if not args.no_plots:
        plotting = _get_plotting()
        outdir = Path(args.outdir)
        tag = args.tag or _tag_for(config)
        label = equalization_label(config)
        if config.dfe_taps > 0:
            label += " (eye pre-DFE)"
        color = _color_for(config, plotting)
        eye_path = plotting.plot_eyes(
            [
                plotting.EyePanel(
                    result=result,
                    metrics=metrics,
                    label=label,
                    color=color,
                )
            ],
            outdir / f"eye_{tag}.png",
            title=f"{scenario_title(config)} - eye diagram",
            subtitle=scenario_line(config),
            dpi=args.dpi,
        )
        bathtub_path = plotting.plot_bathtub(
            [plotting.BathtubCurve(metrics=metrics, label=label, color=color)],
            outdir / f"bathtub_{tag}.png",
            title=f"Timing bathtub - {scenario_title(config)}",
            subtitle=(
                f"{scenario_line(config)} | "
                f"dotted line = SER target {format_rate(metrics.target_ser)}"
            ),
            dpi=args.dpi,
        )
        print(f"Wrote {eye_path}")
        print(f"Wrote {bathtub_path}")
    return 0


def _demo_rows(
    entries: Sequence[tuple[str, LinkConfig, LinkMetrics, LinkResult]],
) -> list[list[str]]:
    rows: list[list[str]] = []
    for _, config, metrics, _ in entries:
        rows.append(
            [
                equalization_label(config, include_dfe=True),
                format_rate(metrics.measured_ser),
                format_rate(metrics.gaussian_ser_center),
                f"{metrics.eye_height:.2f}",
                f"{metrics.eye_width:.3f}",
            ]
        )
    return rows


def _demo_table(
    config: LinkConfig,
    entries: Sequence[tuple[str, LinkConfig, LinkMetrics, LinkResult]],
) -> None:
    print()
    print(scenario_title(config))
    print(scenario_line(config))
    headers = [
        "configuration",
        "measured SER",
        "Gaussian SER",
        "eye height",
        f"eye width @ {format_rate(entries[0][2].target_ser)}",
    ]
    _print_table(headers, _demo_rows(entries))


def command_demo(args: argparse.Namespace) -> int:
    plotting = _get_plotting()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    base = LinkConfig(
        n_symbols=args.symbols,
        sps=args.sps,
        seed=args.seed,
        dfe_taps=0,
    )
    base_raw = replace(base, ctle_db=0.0, ffe_taps=0)
    base_ctle = replace(base, ffe_taps=0)
    base_eq = base

    def simulate_and_evaluate(config: LinkConfig):
        result = simulate(config)
        metrics = evaluate_link(
            result,
            target_ser=args.target_ser,
            n_offsets=args.bathtub_points,
        )
        return result, metrics

    raw_result, raw_metrics = simulate_and_evaluate(base_raw)
    ctle_result, ctle_metrics = simulate_and_evaluate(base_ctle)
    eq_result, eq_metrics = simulate_and_evaluate(base_eq)

    pam4_panels = [
        plotting.EyePanel(
            result=raw_result,
            metrics=raw_metrics,
            label=equalization_label(base_raw),
            color=plotting.RAW_COLOR,
        ),
        plotting.EyePanel(
            result=ctle_result,
            metrics=ctle_metrics,
            label=equalization_label(base_ctle),
            color=plotting.CTLE_COLOR,
        ),
        plotting.EyePanel(
            result=eq_result,
            metrics=eq_metrics,
            label=equalization_label(base_eq),
            color=plotting.EQ_COLOR,
        ),
    ]
    subtitle = scenario_line(base)
    files: list[Path] = []
    files.append(
        plotting.plot_eyes(
            [pam4_panels[0], pam4_panels[2]],
            outdir / "eye_pam4_compare.png",
            title=f"{scenario_title(base)} - raw vs equalized",
            subtitle=subtitle,
            dpi=args.dpi,
        )
    )
    files.append(
        plotting.plot_eyes(
            pam4_panels,
            outdir / "eye_pam4_stages.png",
            title=f"{scenario_title(base)} - equalization stages",
            subtitle=subtitle,
            dpi=args.dpi,
        )
    )
    files.append(
        plotting.plot_bathtub(
            [
                plotting.BathtubCurve(
                    metrics=raw_metrics,
                    label=equalization_label(base_raw),
                    color=plotting.RAW_COLOR,
                ),
                plotting.BathtubCurve(
                    metrics=ctle_metrics,
                    label=equalization_label(base_ctle),
                    color=plotting.CTLE_COLOR,
                ),
                plotting.BathtubCurve(
                    metrics=eq_metrics,
                    label=equalization_label(base_eq),
                    color=plotting.EQ_COLOR,
                ),
            ],
            outdir / "bathtub_pam4.png",
            title=f"Timing bathtub - {scenario_title(base)}",
            subtitle=(
                f"{subtitle} | "
                f"dotted line = SER target {format_rate(args.target_ser)}"
            ),
            dpi=args.dpi,
        )
    )

    _demo_table(
        base,
        [
            ("raw", base_raw, raw_metrics, raw_result),
            ("ctle", base_ctle, ctle_metrics, ctle_result),
            ("equalized", base_eq, eq_metrics, eq_result),
        ],
    )

    if not args.skip_nrz:
        # NRZ gets a more stressed channel so the raw eye is visibly closed.
        nr_base = replace(
            base, modulation="nrz", baud=56e9, channel_bw=0.20
        )
        nr_raw = replace(nr_base, ctle_db=0.0, ffe_taps=0)
        nr_eq = replace(nr_base, dfe_taps=0)
        nr_raw_result, nr_raw_metrics = simulate_and_evaluate(nr_raw)
        nr_eq_result, nr_eq_metrics = simulate_and_evaluate(nr_eq)

        files.append(
            plotting.plot_eyes(
                [
                    plotting.EyePanel(
                        result=nr_raw_result,
                        metrics=nr_raw_metrics,
                        label=equalization_label(nr_raw),
                        color=plotting.RAW_COLOR,
                    ),
                    plotting.EyePanel(
                        result=nr_eq_result,
                        metrics=nr_eq_metrics,
                        label=equalization_label(nr_eq),
                        color=plotting.EQ_COLOR,
                    ),
                ],
                outdir / "eye_nrz_compare.png",
                title=f"{scenario_title(nr_base)} - raw vs equalized",
                subtitle=scenario_line(nr_base),
                dpi=args.dpi,
            )
        )
        files.append(
            plotting.plot_bathtub(
                [
                    plotting.BathtubCurve(
                        metrics=nr_raw_metrics,
                        label=equalization_label(nr_raw),
                        color=plotting.RAW_COLOR,
                    ),
                    plotting.BathtubCurve(
                        metrics=nr_eq_metrics,
                        label=equalization_label(nr_eq),
                        color=plotting.EQ_COLOR,
                    ),
                ],
                outdir / "bathtub_nrz.png",
                title=f"Timing bathtub - {scenario_title(nr_base)}",
                subtitle=(
                    f"{scenario_line(nr_base)} | "
                    f"dotted line = SER target {format_rate(args.target_ser)}"
                ),
                dpi=args.dpi,
            )
        )
        _demo_table(
            nr_base,
            [
                ("raw", nr_raw, nr_raw_metrics, nr_raw_result),
                ("equalized", nr_eq, nr_eq_metrics, nr_eq_result),
            ],
        )

    print()
    print("Wrote:")
    for file in files:
        print(f"  {file}")
    return 0


def _add_sweep_axis_options(
    parser: argparse.ArgumentParser, axis: str, default_param: str
) -> None:
    parser.add_argument(
        f"--{axis}-param",
        choices=tuple(SWEEP_PARAMS),
        default=default_param,
        help=f"parameter on the {axis} axis (default: {default_param})",
    )
    parser.add_argument(
        f"--{axis}-start",
        type=float,
        default=None,
        help="first value on the axis (default depends on the parameter)",
    )
    parser.add_argument(
        f"--{axis}-stop",
        type=float,
        default=None,
        help="last value on the axis (default depends on the parameter)",
    )
    parser.add_argument(
        f"--{axis}-points",
        type=int,
        default=None,
        help="number of points on the axis",
    )


def _sweep_grid(args: argparse.Namespace, prefix: str) -> np.ndarray:
    token = getattr(args, f"{prefix}_param")
    default_start, default_stop, default_points = SWEEP_RANGES[token]
    start = getattr(args, f"{prefix}_start")
    stop = getattr(args, f"{prefix}_stop")
    points = getattr(args, f"{prefix}_points")
    start = default_start if start is None else start
    stop = default_stop if stop is None else stop
    points = default_points if points is None else points
    if not np.isfinite(start) or not np.isfinite(stop):
        raise ValueError("sweep bounds must be finite")
    if points < 2:
        raise ValueError("sweep points must be at least 2")
    if start >= stop:
        raise ValueError("sweep start must be less than sweep stop")
    return np.linspace(float(start), float(stop), int(points))


def _sweep_description(config: LinkConfig, swept_fields: set[str]) -> str:
    parts = [
        f"PRBS{config.prbs_order}",
        f"{config.n_symbols:,} symbols",
        f"{config.sps} samples/UI",
    ]
    if "channel_bw" not in swept_fields:
        parts.append(
            f"channel BW {config.channel_bw:g}x baud, order {config.channel_order}"
        )
    if "snr_db" not in swept_fields:
        parts.append("noise-free" if config.snr_db is None else f"SNR {config.snr_db:g} dB")
    eq_parts: list[str] = []
    if config.tx_ffe_taps:
        tx_label = ",".join(f"{tap:g}" for tap in config.tx_ffe_taps)
        eq_parts.append(f"Tx FFE [{tx_label}]")
    if "ctle_db" not in swept_fields and config.ctle_db > 0:
        eq_parts.append(f"CTLE {config.ctle_db:g} dB")
    if config.ffe_taps > 0:
        eq_parts.append(f"{config.ffe_taps}-tap FFE")
    if config.dfe_taps > 0:
        eq_parts.append(f"{config.dfe_taps}-tap DFE")
    if eq_parts:
        parts.append(" + ".join(eq_parts))
    if config.rj_ui > 0:
        parts.append(f"RJ {config.rj_ui:g} UI rms")
    if config.dj_ui > 0:
        parts.append(f"DJ {config.dj_ui:g} UI")
    return " | ".join(parts)


def _format_sweep_value(metric: str, value: float) -> str:
    if metric in SWEEP_LOG_METRICS:
        return format_rate(value)
    if metric == "eye_width":
        return f"{value:.3f}"
    return f"{value:.2f}"


def command_sweep(args: argparse.Namespace) -> int:
    config = _config_from_args(args)
    x_field = SWEEP_PARAMS[args.x_param]
    y_field = SWEEP_PARAMS[args.y_param]
    if x_field == y_field:
        raise ValueError("x and y must sweep different parameters")
    x_values = _sweep_grid(args, "x")
    y_values = _sweep_grid(args, "y")
    metric = args.metric
    metric_label = SWEEP_METRIC_LABELS[metric]

    print(scenario_title(config))
    print(_sweep_description(config, {x_field, y_field}))
    print(
        f"Sweeping {x_values.size} x {y_values.size} = "
        f"{x_values.size * y_values.size} link configurations; "
        f"metric: {metric_label}"
    )

    grid = sweep_link(
        config,
        x_param=x_field,
        x_values=x_values,
        y_param=y_field,
        y_values=y_values,
        target_ser=args.target_ser,
        n_offsets=args.bathtub_points,
    )
    values = grid.metric_array(metric)

    headers = ["y \\ x", *[f"{value:.4g}" for value in grid.x_values]]
    rows = [
        [f"{y:.4g}", *[_format_sweep_value(metric, value) for value in values[iy]]]
        for iy, y in enumerate(grid.y_values)
    ]
    _print_table(headers, rows)

    plotting = _get_plotting()
    out_path = Path(args.out)
    csv_path = Path(args.csv) if args.csv else out_path.with_suffix(".csv")
    grid.write_csv(csv_path)
    plot_path = plotting.plot_sweep(
        grid.x_values,
        grid.y_values,
        values,
        out_path,
        x_label=SWEEP_AXIS_LABELS[x_field],
        y_label=SWEEP_AXIS_LABELS[y_field],
        metric_label=metric_label,
        log_scale=metric in SWEEP_LOG_METRICS,
        value_format=lambda value: _format_sweep_value(metric, value),
        title=f"{scenario_title(config)} - {metric_label} sweep",
        subtitle=(
            f"{_sweep_description(config, {x_field, y_field})} | "
            f"target SER {format_rate(args.target_ser)}"
        ),
        dpi=args.dpi,
    )
    print(f"Wrote {plot_path}")
    print(f"Wrote {csv_path}")
    return 0


def _parse_float_list(raw: str, label: str) -> list[float]:
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        raise ValueError(f"{label} needs at least one value")
    try:
        return [float(part) for part in parts]
    except ValueError as exc:
        raise ValueError(f"{label} must be a comma-separated list of numbers") from exc


def _parse_int_list(raw: str, label: str) -> list[int]:
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        raise ValueError(f"{label} needs at least one value")
    try:
        return [int(part) for part in parts]
    except ValueError as exc:
        raise ValueError(f"{label} must be a comma-separated list of integers") from exc


def command_design(args: argparse.Namespace) -> int:
    config = _config_from_args(args)
    ctle_values = sorted(set(_parse_float_list(args.ctle_values, "--ctle-values")))
    ffe_taps = sorted(set(_parse_int_list(args.ffe_taps, "--ffe-taps")))
    total = len(ctle_values) * len(ffe_taps)

    print(scenario_title(config))
    print(_sweep_description(replace(config, ffe_taps=0), {"ctle_db"}))
    print(
        f"Searching {len(ctle_values)} x {len(ffe_taps)} = {total} CTLE/FFE "
        f"configurations; target SER {format_rate(args.target_ser)}"
    )
    print(
        "  A candidate passes when both measured and Gaussian-fit SER are at "
        "or below the target; the frontier is over CTLE peaking and FFE taps."
    )
    progress_step = max(1, total // 8)

    def report(completed: int, count: int) -> None:
        if completed == count or completed % progress_step == 0:
            print(f"  searched {completed}/{count}", flush=True)

    result = design_link(
        config,
        target_ser=args.target_ser,
        ctle_values=ctle_values,
        ffe_taps=ffe_taps,
        n_offsets=args.bathtub_points,
        progress=report,
    )
    print(
        f"{result.passing_count} of {total} configurations meet target "
        f"{format_rate(args.target_ser)} "
        "(measured and Gaussian SER are both at or below target)."
    )
    if result.frontier:
        headers = [
            "CTLE dB",
            "FFE taps",
            "Gaussian SER",
            "measured SER",
            "eye width",
            "eye height",
        ]
        rows = [
            [
                f"{point.ctle_db:g}",
                str(point.ffe_taps),
                format_rate(point.gaussian_ser_center),
                format_rate(point.measured_ser),
                f"{point.eye_width:.3f}",
                f"{point.eye_height:.2f}",
            ]
            for point in result.frontier
        ]
        print(
            "Pareto frontier (no other passing candidate uses no more of both "
            "with at least one strictly lower):"
        )
        _print_table(headers, rows)
    else:
        print(
            "No configuration in this grid passes at target "
            f"{format_rate(args.target_ser)}; widen the search or relax "
            "--target-ser."
        )

    csv_path = result.write_csv(Path(args.csv))
    print(f"Wrote {csv_path}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="serdeslab",
        description=(
            "Explore PAM4/NRZ serial links: PRBS patterns, lossy channels, "
            "CTLE, FFE/DFE, eye diagrams and timing bathtubs."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser(
        "run",
        help="simulate one link and write an eye diagram and bathtub",
        description="Simulate one link configuration and report its metrics.",
    )
    _add_config_options(run)
    run.add_argument(
        "--outdir",
        default="serdeslab_out",
        help="directory for PNG output (default: serdeslab_out)",
    )
    run.add_argument(
        "--tag",
        default=None,
        help="file-name tag (default: modulation + baud, e.g. pam4_112gbd)",
    )
    run.add_argument(
        "--no-plots", action="store_true", help="print metrics only"
    )
    run.add_argument(
        "--dpi", type=int, default=DEFAULT_DPI, help="PNG resolution"
    )
    run.set_defaults(func=command_run)

    demo = subparsers.add_parser(
        "demo",
        help="generate the PAM4/NRZ figures used in the README",
        description=(
            "Run the reference PAM4 and NRZ examples and write the eye and "
            "bathtub figures into --outdir."
        ),
    )
    demo.add_argument(
        "--outdir",
        default="docs/images",
        help="directory for PNG output (default: docs/images)",
    )
    demo.add_argument(
        "--symbols",
        type=int,
        default=24_000,
        help="payload symbols per link",
    )
    demo.add_argument("--sps", type=int, default=32, help="samples per UI")
    demo.add_argument("--seed", type=int, default=7, help="random seed")
    demo.add_argument(
        "--target-ser",
        type=float,
        default=DEFAULT_TARGET_SER,
        help="SER used to quote eye width",
    )
    demo.add_argument(
        "--bathtub-points",
        type=int,
        default=DEFAULT_BATHTUB_POINTS,
        help="number of bathtub sampling offsets",
    )
    demo.add_argument(
        "--skip-nrz",
        action="store_true",
        help="only generate the PAM4 figures",
    )
    demo.add_argument(
        "--dpi", type=int, default=DEFAULT_DPI, help="PNG resolution"
    )
    demo.set_defaults(func=command_demo)

    sweep = subparsers.add_parser(
        "sweep",
        help="sweep a metric across channel bandwidth, SNR or CTLE",
        description=(
            "Simulate a two-dimensional grid of link configurations and write "
            "a heat map and CSV. The default grid is quick to run: 6,000 "
            "symbols, 16 samples/UI and 61 bathtub offsets."
        ),
    )
    _add_config_options(sweep)
    sweep.set_defaults(n_symbols=6000, sps=16, bathtub_points=61)
    _add_sweep_axis_options(sweep, "x", "bw")
    _add_sweep_axis_options(sweep, "y", "snr")
    sweep.add_argument(
        "--metric",
        choices=tuple(SWEEP_METRIC_LABELS),
        default="gaussian_ser",
        help="metric shown in the heat map (all metrics go to the CSV)",
    )
    sweep.add_argument(
        "--out",
        default="serdeslab_out/sweep.png",
        help="heat-map output path (default: serdeslab_out/sweep.png)",
    )
    sweep.add_argument(
        "--csv",
        default=None,
        help="CSV output path (default: the heat-map path with .csv)",
    )
    sweep.add_argument(
        "--dpi", type=int, default=DEFAULT_DPI, help="PNG resolution"
    )
    sweep.set_defaults(func=command_sweep)

    design = subparsers.add_parser(
        "design",
        help="search CTLE peaking and FFE length for a target SER",
        description=(
            "Search CTLE peaking and FFE tap count for configurations that "
            "meet a target SER. The result is a CSV of all candidates plus "
            "the Pareto frontier over (CTLE dB, FFE taps). DFE is not part of "
            "the search. Defaults are 24,000 symbols, 32 samples/UI and 61 "
            "bathtub offsets, matching the demo link; use --symbols 6000 "
            "--sps 16 for a quicker, noisier scout."
        ),
    )
    _add_config_options(
        design,
        exclude={"tx-ffe", "ctle", "ffe", "ffe-delay", "dfe", "target-ser"},
    )
    design.add_argument(
        "--target-ser",
        type=float,
        default=DEFAULT_TARGET_SER,
        help="pass/fail target SER and eye-width target (default: 1e-12)",
    )
    design.set_defaults(
        n_symbols=24000,
        sps=32,
        bathtub_points=61,
        tx_ffe="",
        ctle=0.0,
        ffe_taps=0,
        ffe_delay=None,
        dfe_taps=0,
    )
    design.add_argument(
        "--ctle-values",
        default=",".join(f"{value:g}" for value in DEFAULT_CTLE_VALUES),
        help="comma-separated CTLE peaking values in dB; duplicates removed, sorted (default: 0,2,4,6,8,10,12)",
    )
    design.add_argument(
        "--ffe-taps",
        default=",".join(str(value) for value in DEFAULT_FFE_TAPS),
        help="comma-separated FFE tap counts; duplicates removed, sorted (default: 0..7)",
    )
    design.add_argument(
        "--csv",
        default="serdeslab_out/design.csv",
        help="CSV output path (default: serdeslab_out/design.csv)",
    )
    design.set_defaults(func=command_design)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ValueError as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
