"""Build the README figure comparing a raw channel with a transmitter FFE.

Run from the repo root:

    python scripts/build_tx_ffe_demo.py
"""

from __future__ import annotations

from pathlib import Path

from serdeslab import LinkConfig, evaluate_link, simulate
from serdeslab.plotting import EyePanel, plot_eyes

RAW_COLOR = "#f5b65c"
TX_COLOR = "#7bf1dc"


def main() -> int:
    common = dict(
        modulation="pam4",
        baud=112e9,
        n_symbols=24_000,
        sps=32,
        prbs_order=15,
        channel_bw=0.35,
        channel_order=2,
        snr_db=30.0,
        ctle_db=0.0,
        ffe_taps=0,
        dfe_taps=0,
        seed=7,
    )
    raw = simulate(LinkConfig(**common))
    shaped = simulate(LinkConfig(**common, tx_ffe_taps=(-0.1, 1.0, -0.1)))
    raw_metrics = evaluate_link(raw, target_ser=1e-12, n_offsets=201)
    shaped_metrics = evaluate_link(shaped, target_ser=1e-12, n_offsets=201)

    output = Path("docs/images/tx_ffe_pam4.png")
    plot_eyes(
        [
            EyePanel(
                result=raw,
                metrics=raw_metrics,
                label="Raw channel",
                color=RAW_COLOR,
            ),
            EyePanel(
                result=shaped,
                metrics=shaped_metrics,
                label="Tx FFE [-0.1, 1, -0.1]",
                color=TX_COLOR,
            ),
        ],
        output,
        title="PAM4 112 GBd - raw channel vs transmitter FFE",
        subtitle=(
            "PRBS15 | 24,000 symbols | 32 samples/UI | channel BW 0.35x baud | "
            "SNR 30 dB | no Rx equalization"
        ),
        n_traces=1500,
    )
    print(f"Wrote {output}")
    print(
        f"Raw: measured SER {raw_metrics.measured_ser:.3g}, "
        f"Gaussian SER {raw_metrics.gaussian_ser_center:.3g}, "
        f"eye height {raw_metrics.eye_height:.3f}"
    )
    print(
        f"Tx FFE: measured SER {shaped_metrics.measured_ser:.3g}, "
        f"Gaussian SER {shaped_metrics.gaussian_ser_center:.3g}, "
        f"eye height {shaped_metrics.eye_height:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
