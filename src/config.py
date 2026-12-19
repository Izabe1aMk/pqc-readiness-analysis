"""Shared configuration and group-aware evaluation utilities."""

import hashlib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parent.parent
TARGET = "observed_pqc_negotiation"
DOMAIN = "official_domain_candidate"
VERSION = "bfbb69ce-c0fb-55ec-a86b-84107aaafcc4"
SEED = 42
RANK = ["measurement_tranco_rank"]
ORG = ["sector", "country", "region"]
INFRA = [
    "measurement_edge_provider",
    "measurement_cert_key_alg",
    "measurement_cert_key_bits",
    "measurement_cert_issuer_org",
    "measurement_cert_validity_days",
]
FEATURES = {
    "rank_only": RANK,
    "organization": RANK + ORG,
    "infrastructure_association": RANK + INFRA,
    "combined_association": RANK + ORG + INFRA,
}
NUMERIC = RANK + ["measurement_cert_key_bits", "measurement_cert_validity_days"]
GOOD_METADATA = ["PARTIALLY_VERIFIED", "PARTIAL_REVIEW", "PROVISIONALLY_CORROBORATED"]


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm_name(v):
    return (
        ""
        if pd.isna(v)
        else "".join(
            c for c in unicodedata.normalize("NFKC", str(v)).casefold() if c.isalnum()
        )
    )


def host(v):
    return (
        "" if pd.isna(v) else re.sub(r"^www\.", "", str(v).strip().lower().rstrip("."))
    )


def make_groups(df):
    # Link exact normalized names, QIDs, candidate and effective hosts.
    # Not a complete corporate ownership or public-suffix resolver.
    parent = list(range(len(df)))
    seen = {}

    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (_, r) in enumerate(df.iterrows()):
        qid = str(r.get("wikidata_qid", "")).strip()
        name = norm_name(r.get("organization_name"))
        keys = [
            ("qid", qid if re.fullmatch(r"Q\d+", qid) else ""),
            ("name", name if len(name) >= 4 else ""),
            ("host", host(r[DOMAIN])),
            ("host", host(r.get("measurement_effective_host"))),
        ]
        for k in keys:
            if not k[1]:
                continue
            if k in seen:
                parent[find(i)] = find(seen[k])
            else:
                seen[k] = i
    return [f"group_{find(i):05d}" for i in range(len(df))]


def cv_splits(df, n=4):
    cv = StratifiedGroupKFold(n_splits=n, shuffle=True, random_state=SEED)
    splits = list(cv.split(df, df[TARGET], df.group_id))
    for tr, va in splits:
        assert not set(df.iloc[tr].group_id) & set(df.iloc[va].group_id)
        if df.iloc[tr][TARGET].nunique() != 2 or df.iloc[va][TARGET].nunique() != 2:
            raise ValueError("A fold has only one class")
    return splits


def load_splits(a):
    p = a.out / "data/processed" / "ml_dataset.csv"
    s = a.out / "data/audit" / "split_assignments.csv"
    m = json.loads(
        (a.out / "results/manifests" / "split_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    if (
        digest(p) != m["clean_sha256"]
        or digest(a.input) != m["input_sha256"]
        or digest(s) != m["split_sha256"]
    ):
        raise ValueError("Data or split changed: rerun prepare and train.")
    # Preserve the original order. Bootstrap indices depend on row positions.
    clean = pd.read_csv(p, low_memory=False)
    assignments = pd.read_csv(s)
    if len(clean) != len(assignments):
        raise ValueError("Split and dataset lengths differ")
    df = clean.merge(
        assignments[[DOMAIN, "group_id", "split"]],
        on=[DOMAIN, "group_id"],
        how="left",
        sort=False,
        indicator=True,
        validate="one_to_one",
    )
    if (
        not df["_merge"].eq("both").all()
        or not df["split"].isin(["train", "test"]).all()
        or df.group_id.isna().any()
    ):
        raise ValueError("Missing or invalid split assignment")
    train = df[df.split == "train"].reset_index(drop=True)
    test = df[df.split == "test"].reset_index(drop=True)
    if train.empty or test.empty:
        raise ValueError("Empty partition")
    if set(train.group_id) & set(test.group_id):
        raise ValueError("Train and test share a group")
    return train, test


def scores(y, pred, proba):
    return {
        "accuracy": accuracy_score(y, pred),
        "balanced_accuracy": balanced_accuracy_score(y, pred),
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "roc_auc": roc_auc_score(y, proba) if len(set(y)) == 2 else np.nan,
        "average_precision": average_precision_score(y, proba)
        if len(set(y)) == 2
        else np.nan,
    }


def selected_models(a):
    m = json.loads(
        (a.out / "results/manifests" / "model_selection.json").read_text(
            encoding="utf-8"
        )
    )
    if m["split_sha256"] != digest(a.out / "data/audit" / "split_assignments.csv") or m[
        "clean_sha256"
    ] != digest(a.out / "data/processed" / "ml_dataset.csv"):
        raise ValueError("Rerun training for current split")
    return m["winners"]
