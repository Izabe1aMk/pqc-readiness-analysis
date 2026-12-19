import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from src.collection.integration import prepare_screening, read_cache
from src.config import DOMAIN, ROOT, TARGET, digest


class StudySnapshot(unittest.TestCase):
    def test_frozen_data(self):
        manifest = json.loads(
            (ROOT / "results/manifests/split_manifest.json").read_text()
        )
        for path, key in [
            ("processed/integrated_dataset", "input"),
            ("processed/ml_dataset", "clean"),
            ("audit/split_assignments", "split"),
        ]:
            self.assertEqual(
                digest(ROOT / "data" / (path + ".csv")), manifest[key + "_sha256"]
            )
        raw = pd.read_csv(
            ROOT / "data/processed/integrated_dataset.csv", low_memory=False
        )
        self.assertTrue(raw[DOMAIN].is_unique)
        self.assertEqual(
            (len(raw), raw[TARGET].isna().sum(), raw[TARGET].sum()), (2180, 498, 1110)
        )

    def test_sampling_and_screening(self):
        source = ROOT / "data/sources"
        screen = prepare_screening(source, source / "reviewed_baseline.csv")
        self.assertEqual(
            set(screen[DOMAIN]),
            set(pd.read_csv(source / "screened_domains.csv")[DOMAIN]),
        )
        self.assertEqual(len(screen), 5816)
        q = pd.read_csv(ROOT / "data/audit/sampling_shortages.csv")
        self.assertEqual((len(q), q.selected.sum(), q.shortage.sum()), (50, 1980, 320))

    def test_incompatible_cache(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "snapshot_cache.json").write_text(
                '{"table":"other","version":"old"}'
            )
            with self.assertRaises(ValueError):
                read_cache(Path(tmp))
