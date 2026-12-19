"""Run the frozen course study or explicitly request fresh collection."""

import argparse
import os
from pathlib import Path

from src.config import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = ["prepare", "eda", "train", "evaluate", "diagnostics"]
    parser.add_argument("--stage", choices=stages + ["all", "collect"], default="all")
    parser.add_argument(
        "--input", type=Path, default=ROOT / "data/processed/integrated_dataset.csv"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "local-runs/course")
    parser.add_argument("--contact", help="Research contact for live collection")
    parser.add_argument(
        "--discover",
        action="store_true",
        help="Refresh Wikidata discovery in the collection workspace",
    )
    parser.add_argument("--max-new-lookups", type=int, default=6000)
    parser.add_argument(
        "--smoke", action="store_true", help="Only check up to five candidate domains"
    )
    a = parser.parse_args()
    a.root = ROOT
    a.out = a.out.resolve()
    if (
        a.out == ROOT
        or a.out in ROOT.parents
        or any(
            p in a.out.parents or p == a.out for p in (ROOT / "data", ROOT / "results")
        )
    ):
        parser.error(
            "Use a separate output directory so the frozen study is preserved."
        )
    if a.stage == "collect":
        if not a.contact or a.max_new_lookups < 1:
            parser.error("Specify --contact and a positive lookup budget.")
        from src.collection.integration import collect

        return collect(a)
    if a.discover or a.smoke:
        parser.error("Live options require --stage collect.")
    os.environ.setdefault("MPLBACKEND", "Agg")
    from src.modeling import data_preparation, diagnostics, eda, evaluation, training

    for sub in [
        "data/processed",
        "data/audit",
        "results/figures",
        "results/metrics",
        "results/models",
        "results/manifests",
    ]:
        (a.out / sub).mkdir(parents=True, exist_ok=True)
    actions = {
        "prepare": [data_preparation.audit, data_preparation.split],
        "eda": [eda.eda],
        "train": [training.train],
        "evaluate": [evaluation.learning_curve, evaluation.evaluate],
        "diagnostics": [
            diagnostics.importance,
            diagnostics.sensitivity,
            diagnostics.errors,
        ],
    }
    for stage, steps in actions.items():
        if a.stage in ("all", stage):
            for step in steps:
                print("Running", step.__name__, flush=True)
                step(a)
    print("Output:", a.out)


if __name__ == "__main__":
    main()
