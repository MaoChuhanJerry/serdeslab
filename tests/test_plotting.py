import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from serdeslab import LinkConfig, evaluate_link, simulate  # noqa: E402
from serdeslab.plotting import (  # noqa: E402
    BathtubCurve,
    EyePanel,
    plot_bathtub,
    plot_eyes,
)


class PlottingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.outdir = Path(cls.tmp.name)
        base = dict(n_symbols=512, sps=8, snr_db=30.0, seed=3)
        cls.raw_config = LinkConfig(**base, ctle_db=0.0, ffe_taps=0, dfe_taps=0)
        cls.eq_config = LinkConfig(**base, ctle_db=6.0, ffe_taps=3, dfe_taps=0)
        cls.raw_result = simulate(cls.raw_config)
        cls.eq_result = simulate(cls.eq_config)
        cls.raw_metrics = evaluate_link(cls.raw_result, target_ser=1e-6, n_offsets=21)
        cls.eq_metrics = evaluate_link(cls.eq_result, target_ser=1e-6, n_offsets=21)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()
        plt.close("all")

    def test_eye_plot_single_and_comparison(self) -> None:
        single = plot_eyes(
            [
                EyePanel(
                    self.eq_result,
                    self.eq_metrics,
                    "CTLE + FFE",
                    color="#22d3ee",
                    n_traces=50,
                )
            ],
            self.outdir / "single.png",
            title="single",
            subtitle="subtitle",
        )
        compare = plot_eyes(
            [
                EyePanel(
                    self.raw_result,
                    self.raw_metrics,
                    "raw",
                    color="#f59e0b",
                    n_traces=50,
                ),
                EyePanel(
                    self.eq_result,
                    self.eq_metrics,
                    "equalized",
                    color="#22d3ee",
                    n_traces=50,
                ),
            ],
            self.outdir / "compare.png",
            title="compare",
            subtitle="subtitle",
        )
        for path in (single, compare):
            self.assertTrue(path.exists())
            self.assertGreater(path.stat().st_size, 5000)

    def test_bathtub_plot(self) -> None:
        path = plot_bathtub(
            [
                BathtubCurve(self.raw_metrics, "raw", "#f59e0b"),
                BathtubCurve(self.eq_metrics, "equalized", "#22d3ee"),
            ],
            self.outdir / "bathtub.png",
            title="bathtub",
            subtitle="subtitle",
        )
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 5000)

    def test_bathtub_rejects_mixed_targets(self) -> None:
        other = evaluate_link(self.eq_result, target_ser=1e-3, n_offsets=21)
        with self.assertRaises(ValueError):
            plot_bathtub(
                [
                    BathtubCurve(self.eq_metrics, "a", "#22d3ee"),
                    BathtubCurve(other, "b", "#f59e0b"),
                ],
                self.outdir / "bad.png",
                title="bad",
                subtitle="bad",
            )


if __name__ == "__main__":
    unittest.main()
