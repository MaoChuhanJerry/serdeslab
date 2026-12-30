import unittest

import numpy as np

from serdeslab.equalizers import (
    apply_dfe_decision_directed,
    apply_fir_samples,
    apply_fir_waveform,
    design_dfe,
    design_ffe,
)


class FfeTests(unittest.TestCase):
    def setUp(self) -> None:
        rng = np.random.default_rng(1)
        self.symbols = rng.choice(np.array([-1.0, 1.0]), size=2048)

    def test_design_ffe_cancels_postcursor_isi(self) -> None:
        symbols = self.symbols
        samples = symbols.copy()
        samples[1:] += 0.5 * symbols[:-1]
        samples[2:] += 0.2 * symbols[:-2]

        taps = design_ffe(
            samples, symbols, taps=7, delay=0, start=200, stop=1800, ridge=1e-12
        )
        np.testing.assert_allclose(taps[:3], [1.0, -0.5, 0.05], atol=1e-3)

        equalized = apply_fir_samples(samples, taps)
        before = np.sqrt(np.mean((samples[200:1800] - symbols[200:1800]) ** 2))
        after = np.sqrt(np.mean((equalized[200:1800] - symbols[200:1800]) ** 2))
        self.assertGreater(before, 0.4)
        self.assertLess(after, 0.01)

    def test_design_ffe_with_delay(self) -> None:
        symbols = self.symbols
        samples = np.zeros_like(symbols)
        samples[1:] = symbols[:-1]
        samples[2:] += 0.4 * symbols[:-2]
        taps = design_ffe(
            samples, symbols, taps=5, delay=1, start=200, stop=1800, ridge=1e-12
        )
        np.testing.assert_allclose(taps[:2], [1.0, -0.4], atol=1e-3)
        equalized = apply_fir_samples(samples, taps)
        after = np.sqrt(
            np.mean((equalized[200:1800] - symbols[199:1799]) ** 2)
        )
        self.assertLess(after, 0.02)

    def test_apply_fir_samples_reference(self) -> None:
        samples = np.array([1.0, 2.0, 3.0, 4.0])
        taps = np.array([1.0, 0.5, -0.25])
        np.testing.assert_allclose(
            apply_fir_samples(samples, taps),
            [1.0, 2.5, 3.75, 5.0],
        )

    def test_apply_fir_waveform_shifts_by_ui(self) -> None:
        waveform = np.arange(20.0)
        taps = np.array([1.0, 2.0])
        np.testing.assert_allclose(
            apply_fir_waveform(waveform, taps, sps=4)[8:12],
            waveform[8:12] + 2.0 * waveform[4:8],
        )

    def test_invalid_design_inputs(self) -> None:
        with self.assertRaises(ValueError):
            design_ffe(self.symbols, self.symbols, 0, 0, 10, 100)
        with self.assertRaises(ValueError):
            design_ffe(self.symbols, self.symbols, 3, 0, 0, 100)


class DfeTests(unittest.TestCase):
    def setUp(self) -> None:
        rng = np.random.default_rng(2)
        self.symbols = rng.choice(np.array([-1.0, 1.0]), size=2048)

    def test_dfe_fit_and_decision_directed_recovery(self) -> None:
        symbols = self.symbols
        delay = 2
        fe_output = np.zeros_like(symbols)
        fe_output[delay:] = symbols[:-delay]
        fe_output[delay + 1 :] += 0.3 * symbols[: -(delay + 1)]

        coeffs = design_dfe(
            fe_output, symbols, delay=delay, taps=1, start=100, stop=1200
        )
        np.testing.assert_allclose(coeffs, [0.3], atol=1e-6)

        values, decisions = apply_dfe_decision_directed(
            fe_output, symbols, "nrz", delay, coeffs, start=1200, stop=1600
        )
        self.assertEqual(values.shape, (400,))
        np.testing.assert_array_equal(decisions, symbols[1198:1598])

    def test_dfe_without_taps_returns_input(self) -> None:
        rng = np.random.default_rng(3)
        symbols = rng.choice(np.array([-1.0, 1.0]), size=100)
        values, decisions = apply_dfe_decision_directed(
            symbols, symbols, "nrz", 0, np.array([]), 20, 80
        )
        np.testing.assert_array_equal(values, symbols[20:80])
        np.testing.assert_array_equal(decisions, symbols[20:80])

    def test_invalid_dfe_inputs(self) -> None:
        with self.assertRaises(ValueError):
            design_dfe(self.symbols, self.symbols, 0, 1, 0, 100)
        with self.assertRaises(ValueError):
            apply_dfe_decision_directed(
                self.symbols, self.symbols, "nrz", 0, np.array([0.1]), 0, 100
            )
        with self.assertRaises(ValueError):
            apply_dfe_decision_directed(
                self.symbols, self.symbols, "pam8", 0, np.array([0.1]), 10, 100
            )


if __name__ == "__main__":
    unittest.main()
