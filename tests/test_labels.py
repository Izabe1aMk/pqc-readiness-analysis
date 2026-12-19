import unittest

import pandas as pd

from src.collection.measurements import VERSION, label
from src.config import DOMAIN, ROOT, TARGET


class MeasurementLabels(unittest.TestCase):
    def test_contradictory_and_missing_evidence(self):
        row = {
            "status": "ok",
            "split_client_hello_bug": False,
            "pqc_kex_supported": True,
            "pqc_posture": "pqc_hybrid",
            "negotiated_group": "X25519MLKEM768",
        }
        self.assertEqual(label(row), 1)
        for change in [
            {"status": "failed"},
            {"pqc_kex_supported": False},
            {"split_client_hello_bug": True},
            {"negotiated_group": ""},
        ]:
            self.assertIsNone(label({**row, **change}))
        row.update(
            pqc_kex_supported=False,
            pqc_posture="classical_tls13",
            negotiated_group="X25519",
        )
        self.assertEqual(label(row), 0)
        self.assertIsNone(label({**row, "negotiated_group": "unknown"}))

    def test_reconstruct_all_labels(self):
        m = pd.read_csv(ROOT / "data/sources/tls_measurements.csv")
        self.assertTrue(m.source_version_id.eq(VERSION).all())
        self.assertTrue(m.host.is_unique)
        lookup = {r["host"]: label(r) for r in m.to_dict("records")}
        raw = pd.read_csv(
            ROOT / "data/processed/integrated_dataset.csv", low_memory=False
        )
        pd.testing.assert_series_equal(
            raw[DOMAIN].map(lookup).astype("Int64"),
            raw[TARGET].astype("Int64"),
            check_names=False,
        )

    def test_offline_export(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from src.collection.measurements import export

        with TemporaryDirectory() as tmp:
            export(
                pd.DataFrame({"_join_host": ["example.org"]}),
                {"records": {"example.org": None}},
                Path(tmp),
            )
            self.assertTrue(
                pd.read_csv(Path(tmp) / "integrated_dataset.csv")[TARGET].isna().all()
            )
