import math
import unittest

import numpy as np

from serdeslab.channel import apply_filter, butterworth_response, ctle_response


class ResponseTests(unittest.TestCase):
    def test_butterworth_dc_and_cutoff(self) -> None:
        for order in (1, 2, 3, 4):
            self.assertAlmostEqual(
                abs(butterworth_response(0.0, fc_baud=0.3, order=order)), 1.0
            )
            self.assertAlmostEqual(
                abs(butterworth_response(0.3, fc_baud=0.3, order=order)),
                1.0 / math.sqrt(2.0),
                places=12,
            )

    def test_butterworth_magnitude_is_monotonic(self) -> None:
        freqs = np.linspace(0.0, 0.5, 50)
        for order in (1, 2, 4):
            mags = np.abs(butterworth_response(freqs, fc_baud=0.1, order=order))
            self.assertTrue(np.all(np.diff(mags) <= 1e-12))

    def test_invalid_butterworth_parameters(self) -> None:
        with self.assertRaises(ValueError):
            butterworth_response([0.1], fc_baud=0.0)
        with self.assertRaises(ValueError):
            butterworth_response([0.1], fc_baud=0.3, order=0)

    def test_ctle_dc_flat_and_high_frequency_peaking(self) -> None:
        freq = np.array([0.0, 0.1, 0.5, 10.0, 200.0])
        flat = ctle_response(freq, zero_baud=0.25, peaking_db=0.0)
        np.testing.assert_allclose(flat, np.ones_like(flat), atol=1e-12)

        peaking = 6.0
        response = ctle_response(freq, zero_baud=0.25, peaking_db=peaking)
        self.assertAlmostEqual(abs(response[0]), 1.0)
        expected_ratio = 10.0 ** (peaking / 20.0)
        self.assertAlmostEqual(abs(response[-1]), expected_ratio, places=5)

    def test_invalid_ctle_parameters(self) -> None:
        with self.assertRaises(ValueError):
            ctle_response([0.1], zero_baud=0.0)
        with self.assertRaises(ValueError):
            ctle_response([0.1], peaking_db=-1.0)


class FilterTests(unittest.TestCase):
    def test_dc_passes_through_filter(self) -> None:
        x = np.ones(4096)
        y = apply_filter(
            x,
            sps=8,
            response=lambda f: butterworth_response(f, fc_baud=0.2, order=2),
        )
        self.assertEqual(y.shape, x.shape)
        self.assertAlmostEqual(float(y[-256:].mean()), 1.0, places=3)

    def test_sine_amplitudes_follow_frequency_response(self) -> None:
        n = 8192
        time = np.arange(n)
        for freq_baud in (0.02, 0.3):
            x = np.sin(2.0 * np.pi * freq_baud * time)
            y = apply_filter(
                x,
                sps=1,
                response=lambda f: butterworth_response(f, fc_baud=0.1, order=2),
            )
            expected = abs(butterworth_response(freq_baud, fc_baud=0.1, order=2))
            measured = math.sqrt(2.0 * float(np.mean(y[-2048:] ** 2)))
            self.assertAlmostEqual(measured, expected, delta=0.015)

    def test_empty_and_invalid_input(self) -> None:
        empty = apply_filter(np.array([]), 8, lambda f: butterworth_response(f))
        self.assertEqual(empty.size, 0)
        with self.assertRaises(ValueError):
            apply_filter(np.zeros((4, 4)), 8, lambda f: butterworth_response(f))


if __name__ == "__main__":
    unittest.main()
