import unittest

import numpy as np

from serdeslab.patterns import (
    map_symbols,
    prbs_bits,
    prbs_symbols,
    slice_index,
    slice_symbols,
)


class PrbsTests(unittest.TestCase):
    def test_prbs7_period_and_balance(self) -> None:
        period = 2**7 - 1
        bits = prbs_bits(7, period * 2 + 4)
        self.assertTrue(np.array_equal(bits[:period], bits[period : 2 * period]))
        self.assertTrue(np.array_equal(bits[:4], bits[2 * period : 2 * period + 4]))
        self.assertEqual(int(bits[:period].sum()), 64)
        self.assertEqual(int((bits[:period] == 0).sum()), 63)

    def test_prbs_periods_for_supported_orders(self) -> None:
        for order in (7, 9, 11, 15):
            period = 2**order - 1
            bits = prbs_bits(order, period + 32)
            self.assertTrue(np.array_equal(bits[:32], bits[period : period + 32]))
            self.assertFalse(np.all(bits == bits[0]))

    def test_invalid_prbs_arguments(self) -> None:
        with self.assertRaises(ValueError):
            prbs_bits(5, 10)
        with self.assertRaises(ValueError):
            prbs_bits(7, -1)

    def test_default_length(self) -> None:
        self.assertEqual(prbs_bits(7, 32).dtype, np.uint8)
        self.assertEqual(prbs_bits(7, 0).size, 0)


class MappingTests(unittest.TestCase):
    def test_nrz_mapping(self) -> None:
        bits = np.array([0, 1, 1, 0], dtype=np.uint8)
        np.testing.assert_array_equal(map_symbols(bits, "nrz"), [-1, 1, 1, -1])

    def test_pam4_gray_mapping(self) -> None:
        bits = np.array([0, 0, 0, 1, 1, 1, 1, 0], dtype=np.uint8)
        symbols = map_symbols(bits, "pam4")
        np.testing.assert_array_equal(symbols, [-3, -1, 1, 3])

        pairs = bits.reshape(-1, 2)
        for left, right in zip(pairs[:-1], pairs[1:]):
            self.assertEqual(int(np.sum(left != right)), 1)

    def test_pam4_requires_even_bits(self) -> None:
        with self.assertRaises(ValueError):
            map_symbols(np.array([0, 1, 0], dtype=np.uint8), "pam4")

    def test_unknown_modulation_and_non_binary_bits(self) -> None:
        with self.assertRaises(ValueError):
            map_symbols(np.array([0, 1], dtype=np.uint8), "pam8")
        with self.assertRaises(ValueError):
            map_symbols(np.array([0, 2], dtype=np.uint8), "nrz")

    def test_slicer_indices(self) -> None:
        self.assertEqual(slice_index(np.array([-1.0, 1.0]), "nrz").tolist(), [0, 1])
        self.assertEqual(
            slice_index(np.array([-3.0, -1.0, 1.0, 3.0]), "pam4").tolist(),
            [0, 1, 2, 3],
        )
        levels, indices = slice_symbols(
            np.array([-2.1, -2.0, 0.1, 1.9, 2.0]), "pam4"
        )
        np.testing.assert_array_equal(indices, [0, 1, 2, 2, 3])
        np.testing.assert_array_equal(levels, [-3, -1, 1, 1, 3])

    def test_prbs_symbols_length(self) -> None:
        self.assertEqual(prbs_symbols(1000, "pam4", 7).size, 1000)
        self.assertEqual(prbs_symbols(1000, "nrz", 7).size, 1000)


if __name__ == "__main__":
    unittest.main()
