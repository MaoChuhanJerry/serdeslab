import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path

import numpy as np

from serdeslab import LinkConfig, evaluate_link, simulate, sweep_link
from serdeslab.cli import main


class SweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = LinkConfig(
            n_symbols=512,
            sps=8,
            ffe_taps=3,
            dfe_taps=0,
            seed=3,
        )
        cls.result = sweep_link(
            cls.config,
            x_values=[0.30, 0.40],
            y_values=[20.0, 30.0],
            target_ser=1e-6,
            n_offsets=21,
        )

    def test_grid_shapes_and_metrics(self) -> None:
        result = self.result
        self.assertEqual(result.x_values.tolist(), [0.30, 0.40])
        self.assertEqual(result.y_values.tolist(), [20.0, 30.0])
        self.assertEqual(result.metric_array("gaussian_ser").shape, (2, 2))
        self.assertEqual(result.metric_array("gaussian_ser_center").shape, (2, 2))
        self.assertIs(
            result.metric_array("gaussian_ser"),
            result.metric_array("gaussian_ser_center"),
        )
        self.assertEqual(result.eye_width.shape, (2, 2))
        self.assertEqual(result.eye_height.shape, (2, 2))
        self.assertTrue(np.all(np.isfinite(result.gaussian_ser_center)))
        self.assertTrue(np.all(np.isfinite(result.eye_height)))
        self.assertTrue(np.all(np.isfinite(result.eye_width)))
        self.assertTrue(np.all(np.isnan(result.measured_ser_dfe)))

    def test_one_point_matches_direct_simulation(self) -> None:
        config = replace(self.config, channel_bw=0.40, snr_db=30.0)
        direct = evaluate_link(
            simulate(config), target_ser=1e-6, n_offsets=21
        )
        self.assertAlmostEqual(
            self.result.gaussian_ser_center[1, 1], direct.gaussian_ser_center
        )
        self.assertAlmostEqual(self.result.eye_width[1, 1], direct.eye_width)
        self.assertAlmostEqual(self.result.measured_ser[1, 1], direct.measured_ser)
        self.assertAlmostEqual(self.result.eye_height[1, 1], direct.eye_height)

    def test_axes_are_sorted_and_deduplicated(self) -> None:
        result = sweep_link(
            self.config,
            x_values=[0.40, 0.30, 0.40],
            y_values=[30.0, 20.0],
            target_ser=1e-6,
            n_offsets=21,
        )
        self.assertEqual(result.x_values.tolist(), [0.30, 0.40])
        self.assertEqual(result.y_values.tolist(), [20.0, 30.0])

    def test_axis_types_and_validation(self) -> None:
        with self.assertRaises(ValueError):
            sweep_link(self.config, x_values=[], y_values=[20.0])
        with self.assertRaises(ValueError):
            sweep_link(self.config, x_values=[0.3], y_param="channel_bw", y_values=[0.4])
        with self.assertRaises(ValueError):
            sweep_link(self.config, x_param="ffe_taps", x_values=[1.0])
        with self.assertRaises(ValueError):
            sweep_link(self.config, x_values=[np.nan])
        with self.assertRaises(ValueError):
            sweep_link(self.config, x_param="ctle_db", x_values=[-1.0])
        with self.assertRaises(ValueError):
            self.result.metric_array("nope")

    def test_dfe_metrics_are_recorded(self) -> None:
        result = sweep_link(
            replace(self.config, dfe_taps=1),
            x_values=[0.35],
            y_values=[30.0],
            target_ser=1e-6,
            n_offsets=21,
        )
        self.assertEqual(result.gaussian_ser_center.shape, (1, 1))
        self.assertTrue(np.isfinite(result.measured_ser_dfe[0, 0]))

    def test_csv_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "nested" / "sweep.csv"
            written = self.result.write_csv(path)
            self.assertEqual(written, path)
            with path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                rows = list(reader)
                headers = reader.fieldnames
            self.assertEqual(len(rows), 4)
            self.assertIn("channel_bw", headers)
            self.assertIn("snr_db", headers)
            self.assertIn("target_ser", headers)
            self.assertIn("gaussian_ser_center", headers)
            self.assertEqual(rows[0]["target_ser"], "1e-06")
            self.assertEqual(rows[0]["measured_ser_dfe"], "")

    def test_measured_ser_metric_alias(self) -> None:
        values = self.result.metric_array("measured_ser")
        self.assertEqual(values.shape, (2, 2))


class SweepCliTests(unittest.TestCase):
    def test_sweep_cli_writes_png_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            out = Path(temp_dir) / "sweep.png"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status = main(
                    [
                        "sweep",
                        "--symbols",
                        "512",
                        "--sps",
                        "8",
                        "--ffe",
                        "3",
                        "--x-start",
                        "0.30",
                        "--x-stop",
                        "0.40",
                        "--x-points",
                        "2",
                        "--y-start",
                        "20",
                        "--y-stop",
                        "30",
                        "--y-points",
                        "2",
                        "--out",
                        str(out),
                    ]
                )
            self.assertEqual(status, 0)
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 1000)
            csv_path = out.with_suffix(".csv")
            self.assertTrue(csv_path.exists())
            with csv_path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 4)
            output = stdout.getvalue()
            self.assertIn("Sweeping 2 x 2 = 4 link configurations", output)
            self.assertIn("Wrote", output)

    def test_sweep_cli_rejects_same_axes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(SystemExit):
                main(
                    [
                        "sweep",
                        "--symbols",
                        "512",
                        "--sps",
                        "8",
                        "--ffe",
                        "3",
                        "--x-param",
                        "bw",
                        "--y-param",
                        "bw",
                        "--out",
                        str(Path(temp_dir) / "sweep.png"),
                    ]
                )


if __name__ == "__main__":
    unittest.main()
