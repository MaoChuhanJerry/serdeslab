import contextlib
import io
import unittest

from serdeslab.cli import main


class CliTests(unittest.TestCase):
    def test_run_without_plots(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            status = main(
                [
                    "run",
                    "--symbols",
                    "512",
                    "--sps",
                    "8",
                    "--ffe",
                    "3",
                    "--dfe",
                    "0",
                    "--no-plots",
                ]
            )
        self.assertEqual(status, 0)
        output = stdout.getvalue()
        self.assertIn("Equalization:", output)
        self.assertIn("Measured SER (before DFE):", output)
        self.assertIn("Eye width at SER", output)

    def test_run_with_tx_ffe(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            status = main(
                [
                    "run",
                    "--symbols",
                    "512",
                    "--sps",
                    "8",
                    "--ctle",
                    "0",
                    "--ffe",
                    "0",
                    "--tx-ffe=-0.1,1.0,-0.1",
                    "--no-plots",
                ]
            )
        self.assertEqual(status, 0)
        output = stdout.getvalue()
        self.assertIn("Tx FFE [-0.1, 1, -0.1]", output)
        self.assertIn("Equalization:", output)

    def test_run_no_noise(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            status = main(
                [
                    "run",
                    "--symbols",
                    "512",
                    "--sps",
                    "8",
                    "--ffe",
                    "0",
                    "--ctle",
                    "0",
                    "--no-noise",
                    "--no-plots",
                ]
            )
        self.assertEqual(status, 0)
        self.assertIn("noise-free", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
