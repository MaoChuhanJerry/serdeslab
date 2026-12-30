import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from serdeslab import LinkConfig
from serdeslab.labdata import LabStage, build_lab_dataset, write_lab_dataset


class LabDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.base = LinkConfig(
            n_symbols=512,
            sps=8,
            ffe_taps=3,
            dfe_taps=0,
            seed=5,
        )
        cls.stages = [
            LabStage(
                "raw",
                "raw channel",
                "#f5b65c",
                replace(cls.base, ctle_db=0.0, ffe_taps=0),
            ),
            LabStage(
                "ctle",
                "CTLE 6 dB",
                "#b3a1ff",
                replace(cls.base, ffe_taps=0),
            ),
            LabStage(
                "eq",
                "CTLE + 3-tap FFE",
                "#7bf1dc",
                cls.base,
            ),
        ]
        cls.dataset = build_lab_dataset(
            cls.stages,
            scenario=cls.base,
            target_ser=1e-6,
            n_offsets=21,
            n_traces=40,
            trace_points=17,
        )

    def test_schema(self) -> None:
        data = self.dataset
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["scenario"]["title"], "PAM4 112 GBd")
        self.assertEqual(data["levels"], [-3.0, -1.0, 1.0, 3.0])
        self.assertEqual(data["thresholds"], [-2.0, 0.0, 2.0])
        self.assertEqual(len(data["x_ui"]), 17)
        self.assertEqual(len(data["stages"]), 3)
        self.assertEqual(
            [stage["id"] for stage in data["stages"]], ["raw", "ctle", "eq"]
        )
        for stage in data["stages"]:
            self.assertEqual(len(stage["traces"]), 40)
            self.assertEqual(len(stage["traces"][0]), 17)
            self.assertEqual(len(stage["bathtub"]["offsets"]), 21)
            self.assertEqual(len(stage["bathtub"]["gaussian"]), 21)
            self.assertEqual(len(stage["bathtub"]["measured"]), 21)
            self.assertEqual(stage["metrics"]["target_ser"], 1e-6)
            self.assertIsNone(stage["metrics"]["measured_ser_dfe"])
            self.assertTrue(np.isfinite(stage["metrics"]["eye_height"]))
        self.assertEqual(data["scenario"]["train_symbols"], 256)
        self.assertEqual(data["scenario"]["eval_symbols"], 256)

    def test_dataset_is_strict_json(self) -> None:
        encoded = json.dumps(self.dataset, allow_nan=False)
        self.assertEqual(json.loads(encoded)["schema_version"], 1)

    def test_dfe_metric_can_be_present(self) -> None:
        stage = LabStage(
            "dfe",
            "CTLE + FFE + DFE",
            "#7bf1dc",
            replace(self.base, dfe_taps=1),
        )
        data = build_lab_dataset(
            [stage],
            scenario=self.base,
            target_ser=1e-6,
            n_offsets=21,
            n_traces=20,
            trace_points=11,
        )
        self.assertIsNotNone(data["stages"][0]["metrics"]["measured_ser_dfe"])

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            build_lab_dataset([], scenario=self.base)
        with self.assertRaises(ValueError):
            build_lab_dataset(
                [self.stages[0], self.stages[0]],
                scenario=self.base,
            )
        different = LabStage(
            "other",
            "other",
            "#ffffff",
            replace(self.base, channel_bw=0.30),
        )
        with self.assertRaises(ValueError):
            build_lab_dataset([different], scenario=self.base)
        with self.assertRaises(ValueError):
            build_lab_dataset(
                [self.stages[0]], scenario=self.base, trace_points=1
            )

    def test_write_json(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "data" / "lab.json"
            written = write_lab_dataset(self.dataset, target)
            self.assertEqual(written, target)
            with target.open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            self.assertEqual(loaded["scenario"]["modulation"], "pam4")
            self.assertEqual(len(loaded["stages"]), 3)


if __name__ == "__main__":
    unittest.main()
