import unittest
from types import SimpleNamespace

import pandas as pd

from src.config import DOMAIN, FEATURES, ROOT, TARGET, cv_splits, load_splits


class GroupProtection(unittest.TestCase):
    def test_inputs_exclude_answer(self):
        forbidden = {
            DOMAIN,
            TARGET,
            "group_id",
            "measurement_pqc_posture",
            "measurement_pqc_kex_supported",
            "measurement_negotiated_group",
            "measurement_status",
            "measurement_lookup_status",
        }
        for features in FEATURES.values():
            self.assertTrue(forbidden.isdisjoint(features))
        self.assertEqual(len(FEATURES["combined_association"]), 9)

    def test_order_and_folds(self):
        a = SimpleNamespace(
            input=ROOT / "data/processed/integrated_dataset.csv", out=ROOT
        )
        train, test = load_splits(a)
        self.assertEqual((len(train), len(test)), (1344, 338))
        self.assertTrue(set(train.group_id).isdisjoint(test.group_id))
        clean = pd.read_csv(ROOT / "data/processed/ml_dataset.csv", low_memory=False)
        for frame in (train, test):
            expected = clean.loc[clean[DOMAIN].isin(frame[DOMAIN]), DOMAIN].tolist()
            self.assertEqual(frame[DOMAIN].tolist(), expected)
        for fit, val in cv_splits(train):
            self.assertTrue(
                set(train.iloc[fit].group_id).isdisjoint(train.iloc[val].group_id)
            )
