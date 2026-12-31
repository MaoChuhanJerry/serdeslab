import unittest

import numpy as np

from serdeslab import LinkConfig, evaluate_link, simulate
from serdeslab.link import effective_ffe_delay, effective_tx_ffe_delay


class LinkTests(unittest.TestCase):
    def base_config(self, **overrides) -> LinkConfig:
        values = dict(
            n_symbols=2048,
            sps=16,
            snr_db=30.0,
            ffe_taps=5,
            dfe_taps=0,
            seed=11,
        )
        values.update(overrides)
        return LinkConfig(**values)

    def test_shapes_and_indices(self) -> None:
        config = self.base_config()
        result = simulate(config)
        total = config.n_symbols + 2 * config.margin
        self.assertEqual(result.symbols.shape, (total,))
        self.assertEqual(result.tx_symbols.shape, (total,))
        np.testing.assert_array_equal(result.tx_symbols, result.symbols)
        self.assertEqual(result.waveform.shape, (total * config.sps,))
        self.assertEqual(result.waveform_eq.shape, result.waveform.shape)
        self.assertEqual(result.samples.shape, (total,))
        self.assertEqual(result.samples_eq.shape, (total,))
        self.assertEqual(result.ffe.shape, (config.ffe_taps,))
        self.assertEqual(result.dfe.size, 0)
        self.assertEqual(result.train_start, config.margin)
        self.assertEqual(result.train_stop, config.margin + 1024)
        self.assertEqual(result.eval_start, result.train_stop)
        self.assertEqual(result.eval_stop, config.margin + config.n_symbols)
        self.assertTrue(0 <= result.timing.phase < config.sps)
        self.assertEqual(result.ffe_delay, config.ffe_taps // 2)

    def test_same_seed_is_reproducible(self) -> None:
        config = self.base_config(ffe_taps=3, dfe_taps=2)
        first = simulate(config)
        second = simulate(config)
        np.testing.assert_array_equal(first.waveform, second.waveform)
        np.testing.assert_array_equal(first.samples, second.samples)
        np.testing.assert_array_equal(first.samples_eq, second.samples_eq)
        np.testing.assert_array_equal(first.ffe, second.ffe)
        np.testing.assert_array_equal(first.dfe, second.dfe)

    def test_equalization_improves_eye_and_error_rate(self) -> None:
        raw_config = self.base_config(
            channel_bw=0.35, snr_db=30.0, ctle_db=0.0, ffe_taps=0, dfe_taps=0
        )
        eq_config = self.base_config(
            channel_bw=0.35, snr_db=30.0, ctle_db=6.0, ffe_taps=5, dfe_taps=0
        )
        raw_result = simulate(raw_config)
        eq_result = simulate(eq_config)
        raw_metrics = evaluate_link(raw_result, n_offsets=61)
        eq_metrics = evaluate_link(eq_result, n_offsets=61)

        self.assertLess(eq_metrics.measured_ser, raw_metrics.measured_ser)
        self.assertLess(eq_metrics.gaussian_ser_center, raw_metrics.gaussian_ser_center)
        self.assertGreater(eq_metrics.eye_height, raw_metrics.eye_height)
        self.assertGreaterEqual(eq_metrics.eye_height, 0.0)

    def test_timing_recovers_flat_channel_samples(self) -> None:
        config = self.base_config(
            modulation="nrz",
            channel_bw=5.0,
            snr_db=45.0,
            ctle_db=0.0,
            ffe_taps=0,
            dfe_taps=0,
            prbs_order=7,
        )
        result = simulate(config)
        indices = np.arange(result.train_start, result.train_stop)
        reference = result.symbols[indices]
        samples = result.samples[indices]
        correlation = np.corrcoef(reference, samples)[0, 1]
        self.assertGreater(correlation, 0.99)

    def test_dfe_run(self) -> None:
        config = self.base_config(ffe_taps=3, dfe_taps=2)
        result = simulate(config)
        self.assertEqual(result.dfe.shape, (2,))
        metrics = evaluate_link(result, n_offsets=41)
        self.assertIsNotNone(metrics.measured_ser_dfe)
        self.assertGreaterEqual(metrics.measured_ser_dfe, 0.0)

    def test_effective_ffe_delay(self) -> None:
        self.assertEqual(effective_ffe_delay(LinkConfig(ffe_taps=0)), 0)
        self.assertEqual(effective_ffe_delay(LinkConfig(ffe_taps=7)), 3)
        self.assertEqual(
            effective_ffe_delay(LinkConfig(ffe_taps=7, ffe_delay=4)), 4
        )

    def test_tx_ffe_applies_causal_fir(self) -> None:
        taps = (0.25, 0.5, 0.25)
        config = self.base_config(tx_ffe_taps=taps, ffe_taps=3)
        result = simulate(config)
        expected = np.convolve(
            result.symbols, np.asarray(taps, dtype=float), mode="full"
        )[: result.symbols.size]
        np.testing.assert_allclose(result.tx_symbols, expected)
        self.assertEqual(result.tx_symbols.shape, result.symbols.shape)
        self.assertTrue(0 <= result.timing.phase < config.sps)

    def test_tx_ffe_improves_raw_eye(self) -> None:
        common = dict(
            n_symbols=4096,
            channel_bw=0.35,
            snr_db=30.0,
            ctle_db=0.0,
            ffe_taps=0,
            dfe_taps=0,
            seed=7,
        )
        plain = simulate(LinkConfig(**common))
        shaped = simulate(LinkConfig(**common, tx_ffe_taps=(-0.1, 1.0, -0.1)))
        plain_metrics = evaluate_link(plain, n_offsets=41)
        shaped_metrics = evaluate_link(shaped, n_offsets=41)
        self.assertLess(
            shaped_metrics.gaussian_ser_center,
            plain_metrics.gaussian_ser_center,
        )
        self.assertLess(shaped_metrics.measured_ser, plain_metrics.measured_ser)
        self.assertGreater(shaped_metrics.eye_height, plain_metrics.eye_height)

    def test_effective_tx_ffe_delay(self) -> None:
        self.assertEqual(effective_tx_ffe_delay(LinkConfig()), 0)
        self.assertEqual(
            effective_tx_ffe_delay(LinkConfig(tx_ffe_taps=(-0.1, 1.0, -0.1))), 1
        )
        self.assertEqual(
            effective_tx_ffe_delay(LinkConfig(tx_ffe_taps=(0.0, 0.0, 1.0, 0.0, 0.0))),
            2,
        )

    def test_invalid_configs(self) -> None:
        with self.assertRaises(ValueError):
            simulate(LinkConfig(modulation="pam8"))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(channel_bw=0.0))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(n_symbols=32))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(ffe_taps=128))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(ffe_taps=20, margin=8))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(rj_ui=-0.1))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(tx_ffe_taps=(0.0, 0.0, 0.0)))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(tx_ffe_taps=(-0.1, -1.0, -0.1)))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(tx_ffe_taps=(-0.1, 1.0, -0.1), margin=10))
        with self.assertRaises(ValueError):
            simulate(LinkConfig(tx_ffe_taps=(0.1, float("nan"), 0.1)))
        with self.assertRaises(ValueError):
            simulate(
                LinkConfig(
                    tx_ffe_taps=(0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
                )
            )
        with self.assertRaises(ValueError):
            simulate(LinkConfig(tx_ffe_taps="abc"))


class JitterTests(unittest.TestCase):
    def test_jitter_changes_the_samples(self) -> None:
        base = dict(n_symbols=1024, sps=16, ffe_taps=3, seed=5)
        quiet = simulate(LinkConfig(**base))
        jittery = simulate(LinkConfig(**base, rj_ui=0.05))
        self.assertFalse(np.array_equal(quiet.samples, jittery.samples))
        self.assertTrue(np.any(jittery.jitter_ui != 0.0))


if __name__ == "__main__":
    unittest.main()
