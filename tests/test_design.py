import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path

import numpy as np

from serdeslab import (
    DEFAULT_CTLE_VALUES,
    DEFAULT_FFE_TAPS,
    DesignResult,
    LinkConfig,
    design_link,
    evaluate_link,
    simulate,
)
from serdeslab.cli import main


def _synthetic_result(target_ser: float = 1e-4) -> DesignResult:
    return DesignResult(
        target_ser=target_ser,
        ctle_values=np.array([0.0, 4.0, 8.0]),
        ffe_taps=np.array([0, 2, 4]),
        measured_ser=np.zeros((3, 3)),
        gaussian_ser_center=np.array(
            [
                [9e-3, 1e-3, 5e-5],
                [2e-3, 2e-5, 1e-5],
                [3e-5, 1e-6, 5e-6],
            ]
        ),
        eye_height=np.ones((3, 3)),
        eye_width=np.ones((3, 3)) * 0.05,
    )


class DesignResultTests(unittest.TestCase):
    def test_pass_rule_uses_both_measured_and_gaussian(self) -> None:
        result = _synthetic_result()
        self.assertEqual(result.passing_count, 6)
        measured = result.measured_ser.copy()
        measured[1, 1] = 5e-4
        result.measured_ser = measured
        self.assertFalse(bool(result.passes[1, 1]))
        self.assertEqual(result.passing_count, 5)

    def test_pareto_frontier(self) -> None:
        result = _synthetic_result()
        frontier = [(point.ctle_db, point.ffe_taps) for point in result.frontier]
        self.assertEqual(frontier, [(8.0, 0), (4.0, 2), (0.0, 4)])

    def test_points_and_records(self) -> None:
        result = _synthetic_result()
        points = result.points
        self.assertEqual(len(points), 9)
        self.assertEqual(
            [(point.ffe_taps, point.ctle_db) for point in points[:4]],
            [(0, 0.0), (0, 4.0), (0, 8.0), (2, 0.0)],
        )
        rows = result.records()
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[1]["ctle_db"], 4.0)
        self.assertEqual(rows[1]["ffe_taps"], 0)
        self.assertTrue(rows[2]["passes"])
        self.assertTrue(rows[2]["frontier"])
        self.assertFalse(rows[0]["passes"])
        self.assertFalse(rows[0]["frontier"])

    def test_csv_roundtrip(self) -> None:
        result = _synthetic_result()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = result.write_csv(Path(temp_dir) / "design.csv")
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 9)
        self.assertEqual(
            rows[0].keys(),
            {
                "ctle_db",
                "ffe_taps",
                "target_ser",
                "measured_ser",
                "gaussian_ser_center",
                "eye_height",
                "eye_width",
                "passes",
                "frontier",
            },
        )
        self.assertEqual(rows[2]["passes"], "true")
        self.assertEqual(rows[2]["frontier"], "true")
        self.assertEqual(rows[0]["passes"], "false")
        self.assertEqual(rows[0]["frontier"], "false")


class DesignLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = LinkConfig(
            n_symbols=512,
            sps=8,
            seed=5,
            ffe_taps=3,
            dfe_taps=0,
        )
        cls.result = design_link(
            cls.config,
            target_ser=1e-2,
            ctle_values=[6.0, 0.0, 6.0],
            ffe_taps=[3, 0],
            n_offsets=21,
        )

    def test_grid_and_sorted_axes(self) -> None:
        result = self.result
        self.assertEqual(result.ctle_values.tolist(), [0.0, 6.0])
        self.assertEqual(result.ffe_taps.tolist(), [0, 3])
        self.assertEqual(result.gaussian_ser_center.shape, (2, 2))
        self.assertEqual(result.measured_ser.shape, (2, 2))
        self.assertEqual(result.eye_width.shape, (2, 2))
        self.assertEqual(result.passes.shape, (2, 2))

    def test_point_matches_direct_simulation(self) -> None:
        config = replace(self.config, ctle_db=6.0, ffe_taps=3, dfe_taps=0)
        metrics = evaluate_link(
            simulate(config), target_ser=1e-2, n_offsets=21
        )
        self.assertAlmostEqual(
            self.result.gaussian_ser_center[1, 1],
            metrics.gaussian_ser_center,
        )
        self.assertAlmostEqual(self.result.eye_width[1, 1], metrics.eye_width)
        self.assertAlmostEqual(self.result.measured_ser[1, 1], metrics.measured_ser)

    def test_every_frontier_point_passes_and_is_nondominated(self) -> None:
        result = self.result
        for point in result.frontier:
            self.assertTrue(point.passes)
        passing = [
            (float(result.ctle_values[ix]), int(result.ffe_taps[iy]))
            for iy, ix in np.argwhere(result.passes)
        ]
        for point in result.frontier:
            dominated = any(
                ctle <= point.ctle_db
                and taps <= point.ffe_taps
                and (ctle < point.ctle_db or taps < point.ffe_taps)
                for ctle, taps in passing
            )
            self.assertFalse(dominated)

    def test_empty_frontier_when_target_is_unreachable(self) -> None:
        result = design_link(
            self.config,
            target_ser=1e-50,
            ctle_values=[0.0, 6.0],
            ffe_taps=[0, 3],
            n_offsets=21,
        )
        self.assertEqual(result.passing_count, 0)
        self.assertEqual(result.frontier, [])
        self.assertTrue(all(not row["passes"] for row in result.records()))
        self.assertTrue(all(not row["frontier"] for row in result.records()))

    def test_progress_callback(self) -> None:
        calls: list[tuple[int, int]] = []
        design_link(
            self.config,
            target_ser=1e-2,
            ctle_values=[0.0, 6.0],
            ffe_taps=[0, 3],
            n_offsets=21,
            progress=lambda completed, total: calls.append((completed, total)),
        )
        self.assertEqual(
            calls,
            [(1, 4), (2, 4), (3, 4), (4, 4)],
        )

    def test_rejects_dfe_and_bad_axes(self) -> None:
        with self.assertRaisesRegex(ValueError, "DFE|dfe"):
            design_link(
                replace(self.config, dfe_taps=2),
                ctle_values=[0.0],
                ffe_taps=[0],
            )
        with self.assertRaises(ValueError):
            design_link(self.config, ctle_values=[], ffe_taps=[0])
        with self.assertRaises(ValueError):
            design_link(self.config, ctle_values=[-1.0], ffe_taps=[0])
        with self.assertRaises(ValueError):
            design_link(self.config, ctle_values=[0.0], ffe_taps=[2.5])
        with self.assertRaises(ValueError):
            design_link(self.config, ctle_values=[0.0], ffe_taps=[0], target_ser=2)


class DesignCliTests(unittest.TestCase):
    def test_design_cli_writes_csv_and_frontier(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "design.csv"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status = main(
                    [
                        "design",
                        "--symbols",
                        "512",
                        "--sps",
                        "8",
                        "--ctle-values",
                        "0,6",
                        "--ffe-taps",
                        "0,3",
                        "--target-ser",
                        "1e-2",
                        "--bathtub-points",
                        "21",
                        "--csv",
                        str(csv_path),
                    ]
                )
            self.assertEqual(status, 0)
            self.assertTrue(csv_path.exists())
            output = stdout.getvalue()
            self.assertIn("Pareto frontier", output)
            self.assertIn("Wrote", output)
            with csv_path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 4)
            self.assertIn("passes", rows[0])
            self.assertIn("frontier", rows[0])

    def test_design_cli_normalizes_duplicate_axes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "design.csv"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status = main(
                    [
                        "design",
                        "--symbols",
                        "512",
                        "--sps",
                        "8",
                        "--ctle-values",
                        "6,0,6",
                        "--ffe-taps",
                        "3,0",
                        "--target-ser",
                        "1e-2",
                        "--bathtub-points",
                        "21",
                        "--csv",
                        str(csv_path),
                    ]
                )
            self.assertEqual(status, 0)
            self.assertIn("Searching 2 x 2 = 4 CTLE/FFE configurations", stdout.getvalue())
            with csv_path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 4)

    def test_design_cli_reports_unmet_target(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status = main(
                    [
                        "design",
                        "--symbols",
                        "512",
                        "--sps",
                        "8",
                        "--ctle-values",
                        "0",
                        "--ffe-taps",
                        "0",
                        "--target-ser",
                        "1e-12",
                        "--bathtub-points",
                        "21",
                        "--csv",
                        str(Path(temp_dir) / "design.csv"),
                    ]
                )
            self.assertEqual(status, 0)
            self.assertIn("No configuration in this grid passes at target", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
