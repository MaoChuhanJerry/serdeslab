import csv
import json
import math
import re
import unittest
from pathlib import Path

import numpy as np


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.docs = Path(__file__).resolve().parents[1] / "docs"
        cls.html = (cls.docs / "index.html").read_text(encoding="utf-8")
        cls.lab = json.loads((cls.docs / "data" / "lab.json").read_text(encoding="utf-8"))
        cls.design = json.loads(
            (cls.docs / "data" / "design.json").read_text(encoding="utf-8")
        )
        cls.css = (cls.docs / "assets" / "site.css").read_text(encoding="utf-8")

    def test_local_asset_references_exist(self) -> None:
        references = re.findall(r'(?:src|href)="([^"]+)"', self.html)
        local = [
            reference
            for reference in references
            if not reference.startswith(("http://", "https://", "#", "mailto:"))
        ]
        self.assertGreater(len(local), 10)
        for reference in local:
            target = self.docs / reference.split("#", 1)[0].split("?", 1)[0]
            self.assertTrue(target.is_file(), f"missing local asset: {reference}")
        for reference in re.findall(r'srcset="([^"]+)"', self.html):
            self.assertTrue(
                (self.docs / reference).is_file(),
                f"missing srcset asset: {reference}",
            )

    def test_readme_images_and_local_links_exist(self) -> None:
        readme = (self.docs.parent / "README.md").read_text(encoding="utf-8")
        images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme)
        local_images = [
            reference
            for reference in images
            if not reference.startswith(("http://", "https://"))
        ]
        self.assertGreater(len(local_images), 4)
        for reference in local_images:
            self.assertTrue(
                (self.docs.parent / reference).is_file(),
                f"missing README image: {reference}",
            )
        for reference in re.findall(r"\]\((PRODUCT\.md|DESIGN\.md)\)", readme):
            self.assertTrue((self.docs.parent / reference).is_file())

    def test_css_font_references_exist(self) -> None:
        fonts = re.findall(r'url\("([^"]+)"\)', self.css)
        self.assertEqual(len(fonts), 3)
        for font in fonts:
            target = (self.docs / "assets" / font).resolve()
            self.assertTrue(target.is_file(), f"missing font: {font}")

    def test_social_card_exists(self) -> None:
        self.assertTrue((self.docs / "images" / "site-card.png").is_file())
        self.assertIn("images/site-card.png", self.html)

    def test_lab_dataset_shape(self) -> None:
        data = self.lab
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["levels"], [-3.0, -1.0, 1.0, 3.0])
        self.assertEqual(data["thresholds"], [-2.0, 0.0, 2.0])
        self.assertEqual(len(data["x_ui"]), 65)
        self.assertAlmostEqual(data["x_ui"][0], -0.5)
        self.assertAlmostEqual(data["x_ui"][-1], 0.5)
        self.assertEqual(
            [stage["id"] for stage in data["stages"]], ["raw", "ctle", "eq"]
        )
        for stage in data["stages"]:
            self.assertEqual(len(stage["traces"]), 1000)
            self.assertTrue(all(len(trace) == 65 for trace in stage["traces"]))
            self.assertEqual(len(stage["bathtub"]["offsets"]), 201)
            self.assertEqual(len(stage["bathtub"]["gaussian"]), 201)
            self.assertEqual(len(stage["bathtub"]["measured"]), 201)
            self.assertEqual(stage["metrics"]["target_ser"], 1e-12)
            self.assertIsNone(stage["metrics"]["measured_ser_dfe"])
            self.assertTrue(
                all(
                    math.isfinite(value)
                    for key in ("measured_ser", "gaussian_ser_center", "eye_height", "eye_width")
                    for value in [stage["metrics"][key]]
                )
            )
            self.assertTrue(np.isfinite(np.asarray(stage["traces"], dtype=float)).all())
            self.assertTrue(
                np.isfinite(np.asarray(stage["bathtub"]["gaussian"], dtype=float)).all()
            )

    def test_lab_dataset_matches_the_demo_story(self) -> None:
        scenario = self.lab["scenario"]
        self.assertEqual(scenario["title"], "PAM4 112 GBd")
        self.assertEqual(scenario["modulation"], "pam4")
        self.assertEqual(scenario["prbs_order"], 15)
        self.assertEqual(scenario["n_symbols"], 24_000)
        self.assertEqual(scenario["sps"], 32)
        self.assertEqual(scenario["train_symbols"], 12_000)
        self.assertEqual(scenario["eval_symbols"], 12_000)
        self.assertAlmostEqual(scenario["channel_bw"], 0.35)
        self.assertAlmostEqual(scenario["snr_db"], 30.0)

        raw, ctle, equalized = self.lab["stages"]
        self.assertEqual(raw["equalization"], "raw channel")
        self.assertEqual(ctle["equalization"], "CTLE 6 dB")
        self.assertEqual(equalized["equalization"], "CTLE 6 dB + 7-tap FFE")
        self.assertEqual(ctle["config"]["ctle_db"], 6.0)
        self.assertEqual(equalized["config"]["ffe_taps"], 7)
        self.assertEqual(equalized["config"]["ffe_delay"], 3)
        self.assertEqual(equalized["config"]["dfe_taps"], 0)

        self.assertGreater(raw["metrics"]["measured_ser"], 0.01)
        self.assertGreater(ctle["metrics"]["gaussian_ser_center"], 1e-6)
        self.assertLess(equalized["metrics"]["gaussian_ser_center"], 1e-10)
        self.assertGreater(equalized["metrics"]["eye_width"], 0.05)
        self.assertEqual(raw["metrics"]["eye_height"] < 0, True)

    def test_sweep_csv_is_the_plate_grid(self) -> None:
        with (self.docs / "data" / "sweep_pam4.csv").open(
            encoding="utf-8", newline=""
        ) as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 20)
        self.assertEqual({float(row["channel_bw"]) for row in rows}, {0.2, 0.25, 0.3, 0.35, 0.4})
        self.assertEqual({float(row["snr_db"]) for row in rows}, {20.0, 24.0, 28.0, 32.0})
        self.assertEqual({float(row["target_ser"]) for row in rows}, {1e-12})
        self.assertEqual(
            set(rows[0].keys()),
            {
                "channel_bw",
                "snr_db",
                "target_ser",
                "measured_ser",
                "measured_ser_dfe",
                "gaussian_ser_center",
                "eye_height",
                "eye_width",
            },
        )
        values = [float(row["gaussian_ser_center"]) for row in rows]
        self.assertTrue(all(math.isfinite(value) and value > 0 for value in values))
        self.assertEqual(len(set(values)), 20)

    def test_design_dataset_is_the_search_grid(self) -> None:
        data = self.design
        self.assertEqual(data["schema_version"], 1)
        scenario = data["scenario"]
        self.assertEqual(scenario["title"], "PAM4 112 GBd")
        self.assertEqual(scenario["n_symbols"], 24000)
        self.assertEqual(scenario["sps"], 32)
        self.assertEqual(scenario["prbs_order"], 15)
        self.assertEqual(scenario["seed"], 7)
        self.assertEqual(scenario["eval_symbols"], 12000)
        self.assertAlmostEqual(scenario["channel_bw"], 0.35)
        self.assertAlmostEqual(scenario["snr_db"], 30.0)
        self.assertEqual(scenario["dfe_taps"], 0)

        search = data["search"]
        self.assertEqual(search["ctle_db"], [0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0])
        self.assertEqual(search["ffe_taps"], [0, 1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(search["targets"], [1e-3, 1e-4, 1e-6, 1e-9, 1e-12])
        self.assertEqual(search["default_target"], 1e-12)
        self.assertEqual(search["n_offsets"], 61)
        self.assertIn("measured SER", search["criterion"])

        candidates = data["candidates"]
        self.assertEqual(len(candidates), 56)
        self.assertEqual(
            {(row["ctle_db"], row["ffe_taps"]) for row in candidates},
            {(ctle, taps) for ctle in search["ctle_db"] for taps in search["ffe_taps"]},
        )
        for row in candidates:
            for key in ("measured_ser", "gaussian_ser_center", "eye_height", "eye_width"):
                self.assertTrue(math.isfinite(row[key]))

        with (self.docs / "data" / "design_pam4.csv").open(
            encoding="utf-8", newline=""
        ) as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(len(csv_rows), 56)
        self.assertEqual({float(row["target_ser"]) for row in csv_rows}, {1e-12})
        for row in csv_rows:
            expected = (
                float(row["gaussian_ser_center"]) <= 1e-12
                and float(row["measured_ser"]) <= 1e-12
            )
            self.assertEqual(row["passes"], "true" if expected else "false")
            is_frontier = (
                float(row["ctle_db"]) == 0.0 and int(row["ffe_taps"]) == 5
            )
            self.assertEqual(row["frontier"], "true" if is_frontier else "false")

        for image in (
            "design_pam4.png",
            "design_pam4.webp",
            "design_pam4_mobile.webp",
        ):
            self.assertTrue((self.docs / "images" / image).is_file(), f"missing {image}")

    def test_design_frontiers_match_the_page_story(self) -> None:
        candidates = self.design["candidates"]
        search = self.design["search"]

        def frontier(target: float) -> list[tuple[float, int]]:
            passing = [
                row
                for row in candidates
                if row["gaussian_ser_center"] <= target
                and row["measured_ser"] <= target
            ]
            result = []
            for row in passing:
                dominated = any(
                    other["ctle_db"] <= row["ctle_db"]
                    and other["ffe_taps"] <= row["ffe_taps"]
                    and (
                        other["ctle_db"] < row["ctle_db"]
                        or other["ffe_taps"] < row["ffe_taps"]
                    )
                    for other in passing
                )
                if not dominated:
                    result.append((row["ctle_db"], row["ffe_taps"]))
            return sorted(result, key=lambda pair: (pair[1], pair[0]))

        self.assertEqual(frontier(1e-12), [(0.0, 5)])
        self.assertEqual(frontier(1e-4), [(4.0, 0), (0.0, 3)])
        self.assertEqual(frontier(1e-3), [(4.0, 0), (2.0, 2), (0.0, 3)])
        self.assertEqual(search["default_target"], 1e-12)

    def test_site_has_accessible_hooks(self) -> None:
        for marker in (
            'id="top"',
            'class="skip-link"',
            'id="hero-eye"',
            'id="lab-eye"',
            'id="lab-bath"',
            'id="offset"',
            'aria-describedby="offset-help"',
            'id="ser-here"',
            'aria-live="polite"',
            'id="copy-command"',
            'id="copy-status"',
            'role="img"',
            'id="design-map"',
            'id="design-targets"',
            'id="design-answer"',
            'id="design-summary"',
            'id="design-result-title"',
            'id="design-frontier"',
            'id="design-readout"',
            'id="design-data"',
            'id="design-table"',
            'class="design__key"',
            'name="design-target"',
            'data-chart="design"',
            'aria-describedby="design-answer design-summary"',
        ):
            self.assertIn(marker, self.html)


if __name__ == "__main__":
    unittest.main()
