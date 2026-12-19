import matplotlib.pyplot as plt

from src.config import (
    DOMAIN,
    GOOD_METADATA,
    INFRA,
    ORG,
    RANK,
    SEED,
    TARGET,
    cv_splits,
    digest,
    load_splits,
    np,
    pd,
    roc_auc_score,
    scores,
    selected_models,
    write_json,
)
from src.modeling.training import make_model

REPEATS = 10


def importance(a):
    """Training-CV permutation importance on raw columns; never uses holdout labels."""

    train, _ = load_splits(a)
    winners = selected_models(a)
    out = a.out
    out.mkdir(exist_ok=True)
    rows = []
    # Same folds and selected hyperparameters as stage 09; exploratory, not nested CV.
    for track, info in winners.items():
        features = list(info["features"])
        blocks = {f: [f] for f in features}
        # Country and region are correlated; joint permutation retains their relationship.
        if {"country", "region"}.issubset(features):
            blocks["country_and_region_joint"] = ["country", "region"]
        if set(INFRA).issubset(features):
            blocks["infrastructure_joint"] = list(INFRA)
        for fold, (tr, va) in enumerate(cv_splits(train), 1):
            fit, val = train.iloc[tr], train.iloc[va]
            model = make_model(info["model"], features)
            model.fit(fit[features], fit[TARGET])
            x, y = val[features].copy(), val[TARGET]
            baseline = roc_auc_score(y, model.predict_proba(x)[:, 1])
            rng = np.random.default_rng(SEED + fold)
            for repeat in range(1, REPEATS + 1):
                order = rng.permutation(len(x))
                for name, cols in blocks.items():
                    shuffled = x.copy()
                    for col in cols:
                        # Assign positionally, not by the original pandas index.
                        shuffled[col] = x[col].iloc[order].to_numpy()
                    auc = roc_auc_score(y, model.predict_proba(shuffled)[:, 1])
                    rows.append(
                        {
                            "track": track,
                            "model": info["model"],
                            "fold": fold,
                            "repeat": repeat,
                            "feature": name,
                            "kind": "single" if len(cols) == 1 else "joint",
                            "n_validation": len(x),
                            "baseline_auc": baseline,
                            "permuted_auc": auc,
                            "auc_drop": baseline - auc,
                        }
                    )
        print("Permutation importance:", track, flush=True)
    detail = pd.DataFrame(rows)
    detail.to_csv(
        a.out / "results/metrics" / "permutation_importance_repeats.csv", index=False
    )
    folds = detail.groupby(
        ["track", "feature", "kind", "fold"], as_index=False
    ).auc_drop.mean()
    folds.to_csv(
        a.out / "results/metrics" / "permutation_importance_folds.csv", index=False
    )
    summary = (
        folds.groupby(["track", "feature", "kind"])
        .auc_drop.agg(mean_auc_drop="mean", fold_sd="std", folds="count")
        .reset_index()
    )
    summary = summary.sort_values(["track", "mean_auc_drop"], ascending=[True, False])
    summary.to_csv(
        a.out / "results/metrics" / "permutation_importance_summary.csv", index=False
    )
    for track, d in summary[summary.kind.eq("single")].groupby("track"):
        d = d.sort_values("mean_auc_drop")
        fig, ax = plt.subplots(figsize=(9, max(3, 0.45 * len(d) + 1.5)))
        ax.barh(
            d.feature.str.replace("measurement_", "", regex=False),
            d.mean_auc_drop,
            xerr=d.fold_sd.fillna(0),
        )
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set(
            xlabel="Mean validation ROC-AUC decrease (±1 fold SD)",
            title=track.replace("_", " "),
        )
        fig.tight_layout()
        fig.savefig(a.out / "results/figures" / f"importance_{track}.png", dpi=150)
        plt.close(fig)
    write_json(
        a.out / "results/manifests" / "importance_notes.json",
        {
            "repeats_per_fold": REPEATS,
            "split_sha256": digest(a.out / "data/audit" / "split_assignments.csv"),
            "limitations": [
                "Uses selected models and the same training CV folds; exploratory.",
                "Marginal permutations can create unrealistic combinations and correlated features can mask each other.",
                "Joint blocks are not additive with individual effects.",
                "Fold SD is descriptive, not a confidence interval.",
                "Same-snapshot infrastructure is associational, not causal or prospective.",
            ],
        },
    )
    print(summary[summary.track.eq("combined_association")].to_string(index=False))
    print("Saved feature importance in", out)


CONTROL_REPEATS = 3


def no_fallback(df):
    return (
        df["measurement_www_fallback_used"]
        .astype("string")
        .str.lower()
        .isin(["false", "0", "0.0"])
    )


def size_control(pool, reference, rng):
    # Sample whole groups from the full pool to approximately match the stronger-evidence training row count.
    ids = np.array(pool.group_id.unique(), dtype=object, copy=True)
    rng.shuffle(ids)
    counts = pool.groupby("group_id").size().reindex(ids).to_numpy()
    k = int(np.argmin(np.abs(np.cumsum(counts) - len(reference)))) + 1
    return pool[pool.group_id.isin(ids[:k])]


def evaluate(rows, experiment, name, fold, repeat, fit, val, feats, subset, model):
    base = {
        "experiment": experiment,
        "model": name,
        "fold": fold,
        "repeat": repeat,
        "validation_subset": subset,
        "n_train": len(fit),
        "n_validation": len(val),
        "train_positive": int(fit[TARGET].sum()),
        "validation_positive": int(val[TARGET].sum()),
        "n_features": len(feats),
        "features": "|".join(feats),
    }
    assert not set(fit.group_id) & set(val.group_id)
    if model is None or val[TARGET].nunique() != 2:
        rows.append(dict(**base, status="SKIPPED_ONE_CLASS_OR_EMPTY"))
        return
    x, y = val[feats], val[TARGET]
    rows.append(
        dict(
            **base,
            status="OK",
            **scores(y, model.predict(x), model.predict_proba(x)[:, 1]),
        )
    )


def sensitivity(a):
    """Training-only robustness checks: metadata, sample size, feature ablation and endpoint selection."""
    train, _ = load_splits(a)
    winners = selected_models(a)
    out = a.out
    out.mkdir(exist_ok=True)
    name = winners["combined_association"]["model"]
    feats = list(winners["combined_association"]["features"])
    if "measurement_www_fallback_used" not in train:
        raise ValueError(
            "Missing fallback provenance; cannot perform endpoint sensitivity test."
        )
    rows = []
    for fold, (tr, va) in enumerate(cv_splits(train), 1):
        pool, val = train.iloc[tr], train.iloc[va]
        stronger = pool[pool.metadata_status.isin(GOOD_METADATA)]
        masks = {
            "all": val,
            "stronger_metadata": val[val.metadata_status.isin(GOOD_METADATA)],
            "no_www_fallback": val[no_fallback(val)],
        }
        # Keep the same estimator and CV folds, changing only training eligibility or input columns.
        configs = [
            ("all_combined", pool, feats, 1),
            ("stronger_metadata_train", stronger, feats, 1),
            (
                "exclude_conflict_train",
                pool[~pool.metadata_status.eq("CONFLICT_REVIEW")],
                feats,
                1,
            ),
            ("no_www_fallback_train", pool[no_fallback(pool)], feats, 1),
            (
                "without_provider",
                pool,
                [f for f in feats if f != "measurement_edge_provider"],
                1,
            ),
            ("organization_only_same_model", pool, RANK + ORG, 1),
            ("infrastructure_only_same_model", pool, RANK + INFRA, 1),
            ("rank_only_same_model", pool, RANK, 1),
        ]
        if len(stronger):
            for r in range(1, CONTROL_REPEATS + 1):
                configs.append(
                    (
                        "size_matched_all_metadata",
                        size_control(
                            pool, stronger, np.random.default_rng(SEED + 100 * fold + r)
                        ),
                        feats,
                        r,
                    )
                )
        for experiment, fit, columns, repeat in configs:
            model = None
            if fit[TARGET].nunique() == 2:
                model = make_model(name, columns)
                model.fit(fit[columns], fit[TARGET])
            for subset, validation in masks.items():
                evaluate(
                    rows,
                    experiment,
                    name,
                    fold,
                    repeat,
                    fit,
                    validation,
                    columns,
                    subset,
                    model,
                )
        print("Sensitivity fold", fold, "complete", flush=True)
    detail = pd.DataFrame(rows)
    detail.to_csv(
        a.out / "results/metrics" / "sensitivity_fold_scores.csv", index=False
    )
    metrics = [
        "accuracy",
        "balanced_accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "average_precision",
    ]
    ok = detail[detail.status.eq("OK")].copy()
    keys = ["experiment", "validation_subset", "fold"]
    # Average repeated controls within each fold before calculating between-fold SD.
    foldmeans = ok.groupby(keys, as_index=False)[
        ["n_train", "n_validation", *metrics]
    ].mean()
    ref = foldmeans[foldmeans.experiment.eq("all_combined")][
        ["validation_subset", "fold", "roc_auc"]
    ].rename(columns={"roc_auc": "baseline_auc"})
    foldmeans = foldmeans.merge(
        ref, on=["validation_subset", "fold"], validate="many_to_one"
    )
    foldmeans["auc_delta_vs_all_combined"] = foldmeans.roc_auc - foldmeans.baseline_auc
    foldmeans.to_csv(
        a.out / "results/metrics" / "sensitivity_paired_folds.csv", index=False
    )
    summary = foldmeans.groupby(["experiment", "validation_subset"])[
        ["n_train", "n_validation", *metrics, "auc_delta_vs_all_combined"]
    ].agg(["mean", "std"])
    summary.columns = ["_".join(c) for c in summary.columns]
    summary = summary.reset_index()
    summary = summary.merge(
        foldmeans.groupby(["experiment", "validation_subset"])
        .fold.nunique()
        .rename("folds")
        .reset_index()
    )
    summary.to_csv(a.out / "results/metrics" / "sensitivity_summary.csv", index=False)
    for subset, d in summary.groupby("validation_subset"):
        d = d.sort_values("roc_auc_mean")
        fig, ax = plt.subplots(figsize=(9, 5.5))
        ax.barh(d.experiment, d.roc_auc_mean, xerr=d.roc_auc_std.fillna(0))
        ax.set(
            xlim=(0, 1.05),
            xlabel="Mean CV ROC-AUC (±1 fold SD)",
            title="Validation: " + subset.replace("_", " "),
        )
        ax.axvline(0.5, color="black", linestyle="--", linewidth=0.8)
        fig.tight_layout()
        fig.savefig(a.out / "results/figures" / f"sensitivity_{subset}.png", dpi=150)
        plt.close(fig)
    write_json(
        a.out / "results/manifests" / "sensitivity_notes.json",
        {
            "split_sha256": digest(a.out / "data/audit" / "split_assignments.csv"),
            "control_repeats": CONTROL_REPEATS,
            "estimator": name,
            "limitations": [
                "No held-out data used for fitting or scoring here.",
                "Stronger metadata is not fully verified; this restriction changes population composition.",
                "Size controls match row counts approximately using whole groups, not class or sector composition.",
                "Compare experiments within the same validation subset and fold; compare paired AUC deltas.",
                "No-www-fallback restriction is outcome-dependent selection; it is not an independent apex-only analysis.",
                "Apex-specific infrastructure measurements are absent from the integrated CSV. No causal or prospective leakage claim can be established.",
                "All models are exploratory because original model selection reused these folds.",
            ],
        },
    )
    print(
        summary[summary.validation_subset.eq("all")][
            [
                "experiment",
                "n_train_mean",
                "roc_auc_mean",
                "auc_delta_vs_all_combined_mean",
                "folds",
            ]
        ].to_string(index=False)
    )
    print("Saved sensitivity analysis in", out)


MIN_N = 20
MIN_CLASS = 5


def summarize(d):
    y = d[TARGET].to_numpy()
    p = d.prediction.to_numpy()
    tn = int(((y == 0) & (p == 0)).sum())
    fp = int(((y == 0) & (p == 1)).sum())
    fn = int(((y == 1) & (p == 0)).sum())
    tp = int(((y == 1) & (p == 1)).sum())
    n = len(d)
    both = tp + fn > 0 and tn + fp > 0
    ratio = lambda a, b: a / b if b else np.nan
    return {
        "n": n,
        "positive": tp + fn,
        "classical": tn + fp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "accuracy": ratio(tp + tn, n),
        "error_rate": ratio(fp + fn, n),
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "specificity": ratio(tn, tn + fp),
        "false_positive_rate": ratio(fp, tn + fp),
        "false_negative_rate": ratio(fn, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "balanced_accuracy": (ratio(tp, tp + fn) + ratio(tn, tn + fp)) / 2
        if both
        else np.nan,
        "roc_auc": roc_auc_score(y, d.probability) if both else np.nan,
        "mean_probability": d.probability.mean(),
        "small_group": (n < MIN_N or min(tp + fn, tn + fp) < MIN_CLASS),
    }


def errors(a):
    """Describe frozen held-out prediction errors by subgroup; no fitting or threshold tuning."""
    _, test = load_splits(a)
    winners = selected_models(a)
    out = a.out
    out.mkdir(exist_ok=True)
    path = a.out / "results/metrics" / "holdout_predictions.csv"
    pred = pd.read_csv(path)
    required = {
        DOMAIN,
        "track",
        "group_id",
        TARGET,
        "prediction",
        "probability",
        "metadata_status",
    }
    if missing := required - set(pred):
        raise ValueError(f"Missing prediction fields: {missing}")
    if pred.duplicated(["track", DOMAIN]).any():
        raise ValueError("Duplicate prediction rows")
    if set(pred.track) != set(winners):
        raise ValueError("Prediction tracks differ from stage 09")
    if (
        not pred.prediction.isin([0, 1]).all()
        or not pred.probability.between(0, 1).all()
    ):
        raise ValueError("Invalid predictions")
    dimensions = [
        "sector",
        "region",
        "country",
        "measurement_edge_provider",
        "measurement_www_fallback_used",
        "metadata_status",
    ]
    expected = test[[DOMAIN, TARGET, "group_id", "metadata_status"]].rename(
        columns={
            TARGET: "expected_y",
            "group_id": "expected_group",
            "metadata_status": "expected_metadata",
        }
    )
    joined = pred.merge(expected, on=DOMAIN, how="left", validate="many_to_one")
    if not (
        joined[TARGET].eq(joined.expected_y)
        & joined.group_id.eq(joined.expected_group)
        & joined.metadata_status.eq(joined.expected_metadata)
    ).all():
        raise ValueError(
            "Predictions do not match current split labels/groups/metadata"
        )
    for track, d in joined.groupby("track"):
        if set(d[DOMAIN]) != set(test[DOMAIN]):
            raise ValueError(f"Holdout domain mismatch: {track}")
    # Confirm frozen metrics match the saved stage-11 results, if available.
    reported = pd.read_csv(a.out / "results/metrics" / "holdout_metrics.csv")
    reported = reported[reported.subset.eq("all")].set_index("track")
    for track, d in joined.groupby("track"):
        check = summarize(d)
        for key in ["accuracy", "balanced_accuracy", "roc_auc", "f1"]:
            if not np.isclose(check[key], reported.loc[track, key], atol=1e-9):
                raise ValueError(f"Stale prediction/metric file: {track} {key}")
    df = joined.drop(
        columns=["expected_y", "expected_group", "expected_metadata"]
    ).merge(
        test[[DOMAIN, *[c for c in dimensions if c != "metadata_status"]]],
        on=DOMAIN,
        validate="many_to_one",
    )
    df["measurement_edge_provider"] = df.measurement_edge_provider.fillna(
        "Unrecognized provider"
    )
    for c in dimensions:
        df[c] = df[c].fillna("Unknown").astype(str)
    df["outcome"] = np.select(
        [
            (df[TARGET] == 0) & (df.prediction == 0),
            (df[TARGET] == 0) & (df.prediction == 1),
            (df[TARGET] == 1) & (df.prediction == 0),
        ],
        ["TN", "FP", "FN"],
        default="TP",
    )
    rows = []
    for track, d in df.groupby("track"):
        rows.append(
            dict(track=track, dimension="overall", subgroup="all", **summarize(d))
        )
        for dim in dimensions:
            for group, g in d.groupby(dim, dropna=False):
                rows.append(
                    dict(track=track, dimension=dim, subgroup=group, **summarize(g))
                )
        for (sector, region), g in d.groupby(["sector", "region"]):
            rows.append(
                dict(
                    track=track,
                    dimension="sector_region",
                    subgroup=f"{sector} | {region}",
                    **summarize(g),
                )
            )
    summary = pd.DataFrame(rows)
    summary.to_csv(
        a.out / "results/metrics" / "subgroup_error_metrics.csv", index=False
    )
    df[df.outcome.isin(["FP", "FN"])].to_csv(
        a.out / "results/metrics" / "holdout_error_rows.csv", index=False
    )
    combined = summary[summary.track.eq("combined_association")]
    for dim in ["sector", "region", "measurement_edge_provider"]:
        d = combined[combined.dimension.eq(dim)].sort_values("n")
        fig, ax = plt.subplots(figsize=(9, max(4, 0.45 * len(d) + 1.5)))
        labels = [
            f"{s} (n={n})" + (" *" if flag else "")
            for s, n, flag in zip(d.subgroup, d.n, d.small_group)
        ]
        ax.barh(labels, d.error_rate)
        ax.set(
            xlim=(0, 1),
            xlabel="Holdout misclassification rate",
            title=dim.replace("_", " ") + " (* small group)",
        )
        fig.tight_layout()
        fig.savefig(a.out / "results/figures" / f"errors_by_{dim}.png", dpi=150)
        plt.close(fig)
    write_json(
        a.out / "results/manifests" / "error_analysis_notes.json",
        {
            "split_sha256": digest(a.out / "data/audit" / "split_assignments.csv"),
            "predictions_sha256": digest(path),
            "small_group_rule": f"n < {MIN_N} or either class < {MIN_CLASS}",
            "limitations": [
                "Frozen holdout predictions only; descriptive analysis, no tuning.",
                "Do not rank sparse subgroups as reliable estimates; missing metrics are undefined.",
                "Provider unrecognized does not prove absence of a CDN.",
                "Differences may reflect sample composition, metadata errors or snapshot selection; no causal or fairness claim.",
            ],
        },
    )
    print(
        summary[summary.dimension.eq("overall")][
            ["track", "n", "tn", "fp", "fn", "tp", "accuracy", "roc_auc"]
        ].to_string(index=False)
    )
    print("Saved error analysis in", out)
