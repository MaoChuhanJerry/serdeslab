"""Rebuild the data and images consumed by docs/index.html.

Run from the repo root:

    python scripts/build_site_assets.py

The lab dataset uses the same demo configuration as ``serdeslab demo``:
PAM4, 112 GBd, PRBS15, 24,000 symbols, 32 samples/UI, channel BW 0.35x baud,
CTLE 6 dB, 7-tap least-squares FFE, 30 dB SNR, 1e-12 target SER.

The sweep plate uses channel BW 0.20-0.40x baud and SNR 20-32 dB, with 6,000
symbols per point, 16 samples/UI, and the same CTLE and FFE settings.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import numpy as np
from PIL import Image

from serdeslab import LinkConfig, sweep_link
from serdeslab.labels import format_rate
from serdeslab.labdata import LabStage, build_lab_dataset, write_lab_dataset
from serdeslab.plotting import plot_sweep

STAGE_COLORS = {
    "raw": "#f5b65c",
    "ctle": "#b3a1ff",
    "eq": "#7bf1dc",
}
SWEEP_X = np.linspace(0.20, 0.40, 5)
SWEEP_Y = np.linspace(20.0, 32.0, 4)
SWEEP_X_LABEL = "Channel -3 dB bandwidth / baud"
SWEEP_Y_LABEL = "SNR / dB"
SWEEP_SUBTITLE = (
    "PRBS15 | 6,000 symbols | 16 samples/UI | "
    "CTLE 6 dB + 7-tap FFE | target SER 1.00e-12"
)
WEBP_SOURCES = (
    ("eye_pam4_compare.png", "eye_pam4_compare.webp"),
    ("eye_pam4_stages.png", "eye_pam4_stages.webp"),
    ("bathtub_pam4.png", "bathtub_pam4.webp"),
    ("sweep_pam4_plate.png", "sweep_pam4_plate.webp"),
)


def build_stages(base: LinkConfig) -> list[LabStage]:
    raw = replace(base, ctle_db=0.0, ffe_taps=0, dfe_taps=0)
    ctle = replace(base, ffe_taps=0, dfe_taps=0)
    equalized = replace(base, dfe_taps=0)
    return [
        LabStage("raw", "raw channel", STAGE_COLORS["raw"], raw),
        LabStage("ctle", "CTLE 6 dB", STAGE_COLORS["ctle"], ctle),
        LabStage("eq", "CTLE + 7-tap FFE", STAGE_COLORS["eq"], equalized),
    ]


def build_lab_assets(out: Path, n_traces: int, trace_points: int) -> None:
    base = LinkConfig(
        n_symbols=24_000,
        sps=32,
        seed=7,
        dfe_taps=0,
    )
    dataset = build_lab_dataset(
        build_stages(base),
        scenario=base,
        target_ser=1e-12,
        n_offsets=201,
        n_traces=n_traces,
        trace_points=trace_points,
        round_digits=3,
    )
    output = write_lab_dataset(dataset, out)
    print(f"Wrote {output}")
    for stage in dataset["stages"]:
        metrics = stage["metrics"]
        print(
            f"  {stage['label']:<20} "
            f"measured SER {metrics['measured_ser']:.3g}  "
            f"Gaussian SER {metrics['gaussian_ser_center']:.3g}  "
            f"eye width {metrics['eye_width']:.3f} UI"
        )


def build_sweep_assets(
    images_dir: Path,
    data_dir: Path,
    *,
    n_symbols: int,
    sps: int,
    n_offsets: int,
) -> None:
    config = LinkConfig(
        n_symbols=n_symbols,
        sps=sps,
        seed=7,
        dfe_taps=0,
    )
    grid = sweep_link(
        config,
        x_param="channel_bw",
        x_values=SWEEP_X,
        y_param="snr_db",
        y_values=SWEEP_Y,
        target_ser=1e-12,
        n_offsets=n_offsets,
    )
    values = grid.metric_array("gaussian_ser")
    csv_path = grid.write_csv(data_dir / "sweep_pam4.csv")
    common = dict(
        x_label=SWEEP_X_LABEL,
        y_label=SWEEP_Y_LABEL,
        metric_label="Gaussian SER",
        log_scale=True,
        value_format=format_rate,
    )
    titled = plot_sweep(
        grid.x_values,
        grid.y_values,
        values,
        images_dir / "sweep_pam4.png",
        title="PAM4 112 GBd - Gaussian SER sweep",
        subtitle=SWEEP_SUBTITLE,
        **common,
    )
    plate = plot_sweep(
        grid.x_values,
        grid.y_values,
        values,
        images_dir / "sweep_pam4_plate.png",
        **common,
    )
    print(f"Wrote {csv_path}")
    print(f"Wrote {titled}")
    print(f"Wrote {plate}")


def build_webps(images_dir: Path) -> None:
    for source_name, target_name in WEBP_SOURCES:
        source = images_dir / source_name
        if not source.exists():
            print(f"Skipping missing {source}")
            continue
        image = Image.open(source).convert("RGB")
        if image.width > 1600:
            image = image.resize(
                (1600, round(image.height * 1600 / image.width)),
                Image.Resampling.LANCZOS,
            )
        target = images_dir / target_name
        image.save(target, "WEBP", quality=82, method=6)
        print(f"Wrote {target}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default="docs/data/lab.json",
        help="lab dataset output (default: docs/data/lab.json)",
    )
    parser.add_argument("--traces", type=int, default=1000)
    parser.add_argument("--trace-points", type=int, default=65)
    parser.add_argument("--sweep-symbols", type=int, default=6000)
    parser.add_argument("--sweep-sps", type=int, default=16)
    parser.add_argument("--sweep-bathtub-points", type=int, default=61)
    parser.add_argument(
        "--skip-sweep",
        action="store_true",
        help="do not rebuild the sweep plate and CSV",
    )
    parser.add_argument(
        "--skip-webp",
        action="store_true",
        help="do not rebuild the WebP fallback images",
    )
    args = parser.parse_args()

    lab_out = Path(args.out)
    images_dir = lab_out.parent.parent / "images"
    data_dir = lab_out.parent

    build_lab_assets(lab_out, args.traces, args.trace_points)
    if not args.skip_sweep:
        build_sweep_assets(
            images_dir,
            data_dir,
            n_symbols=args.sweep_symbols,
            sps=args.sweep_sps,
            n_offsets=args.sweep_bathtub_points,
        )
    if not args.skip_webp:
        build_webps(images_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
