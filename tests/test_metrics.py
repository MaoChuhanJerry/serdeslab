import unittest

import numpy as np

from serdeslab import LinkConfig, evaluate_link, qfunc, simulate


class QFunctionTests(unittest.TestCase):
    def test_known_values(self) -> None:
        self.assertAlmostEqual(float(qfunc(0.0)), 0.5)
        self.assertAlmostEqual(float(qfunc(1.0)), 0.1586552539, places=8)
        self.assertAlmostEqual(float(qfunc(-1.0)), 0.8413447461, places=8)
        self.assertAlmostEqual(float(qfunc(5.0)), 2.8665157188e-07, places=14)


class MetricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = LinkConfig(
            n_symbols=4096,
            sps=16,
            snr_db=30.0,
            ffe_taps=5,
            dfe_taps=0,
            seed=21,
        )
        cls.result = simulate(cls.config)
        cls.metrics = evaluate_link(cls.result, target_ser=1e-6, n_offsets=61)

    def test_bathtub_shape_and_center(self) -> None:
        metrics = self.metrics
        self.assertEqual(metrics.offsets.size, 61)
        self.assertEqual(metrics.gaussian_ser.size, 61)
        self.assertEqual(metrics.measured_ser_profile.size, 61)
        center = int(np.argmin(np.abs(metrics.offsets)))
        self.assertEqual(metrics.offsets[center], 0.0)
        self.assertAlmostEqual(metrics.gaussian_ser_center, metrics.gaussian_ser[center])
        self.assertTrue(np.all(np.isfinite(metrics.gaussian_ser)))
        self.assertTrue(np.all((metrics.measured_ser_profile >= 0) & (metrics.measured_ser_profile <= 1)))
        self.assertTrue(np.all((metrics.gaussian_ser >= 0) & (metrics.gaussian_ser <= 1)))
        self.assertTrue(np.isfinite(metrics.eye_height))
        self.assertGreaterEqual(metrics.measured_ser, 0.0)
        self.assertIsNone(metrics.measured_ser_dfe)

    def test_tighter_target_does_not_widen_eye(self) -> None:
        loose = evaluate_link(self.result, target_ser=1e-3, n_offsets=61)
        tight = evaluate_link(self.result, target_ser=1e-10, n_offsets=61)
        self.assertGreaterEqual(loose.eye_width, tight.eye_width)
        self.assertGreaterEqual(loose.eye_width, 0.0)

    def test_even_offset_count_is_adjusted(self) -> None:
        metrics = evaluate_link(self.result, n_offsets=60)
        self.assertEqual(metrics.offsets.size, 61)
        self.assertIn(0.0, metrics.offsets)

    def test_invalid_arguments(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_link(self.result, target_ser=0.0)
        with self.assertRaises(ValueError):
            evaluate_link(self.result, target_ser=1.0)
        with self.assertRaises(ValueError):
            evaluate_link(self.result, n_offsets=2)

    def test_dfe_metrics(self) -> None:
        config = LinkConfig(
            n_symbols=2048,
            sps=16,
            snr_db=30.0,
            ffe_taps=3,
            dfe_taps=2,
            seed=34,
        )
        result = simulate(config)
        metrics = evaluate_link(result, target_ser=1e-6, n_offsets=41)
        self.assertIsNotNone(metrics.measured_ser_dfe)
        self.assertGreaterEqual(metrics.measured_ser_dfe, 0.0)


if __name__ == "__main__":
    unittest.main()
