import joblib
import matplotlib.pyplot as plt
from sklearn.metrics import ConfusionMatrixDisplay, RocCurveDisplay

from src.config import (
    DOMAIN,
    GOOD_METADATA,
    SEED,
    TARGET,
    cv_splits,
    load_splits,
    np,
    pd,
    roc_auc_score,
    scores,
    selected_models,
)
from src.modeling.training import make_model


def learning_curve(a):
    """Nested training-group subsets with fixed validation folds, no test-set scoring."""
    train, _ = load_splits(a)
    folds = cv_splits(train)
    winners = selected_models(a)
    rows = []
    for track, info in winners.items():
        feats = info["features"]
        name = info["model"]
        for fold, (tr, va) in enumerate(folds, 1):
            pool = train.iloc[tr]
            val = train.iloc[va]
            groups = np.array(pool.group_id.unique(), dtype=object, copy=True)
            np.random.default_rng(SEED + fold).shuffle(groups)
            for fraction in [0.2, 0.4, 0.6, 0.8, 1.0]:
                subset = pool[
                    pool.group_id.isin(
                        groups[: max(1, int(np.ceil(len(groups) * fraction)))]
                    )
                ]
                if subset[TARGET].nunique() != 2:
                    continue
                model = make_model(name, feats)
                model.fit(subset[feats], subset[TARGET])
                rows.append(
                    {
                        "track": track,
                        "model": name,
                        "fold": fold,
                        "fraction": fraction,
                        "n_train": len(subset),
                        "training_auc": roc_auc_score(
                            subset[TARGET], model.predict_proba(subset[feats])[:, 1]
                        ),
                        "validation_auc": roc_auc_score(
                            val[TARGET], model.predict_proba(val[feats])[:, 1]
                        ),
                    }
                )
        print("Learning curve:", track, flush=True)
    detail = pd.DataFrame(rows)
    detail.to_csv(a.out / "results/metrics" / "learning_curve_folds.csv", index=False)
    summary = (
        detail.groupby(["track", "fraction"])
        .agg(
            n_train_mean=("n_train", "mean"),
            folds=("fold", "nunique"),
            train_mean=("training_auc", "mean"),
            validation_mean=("validation_auc", "mean"),
            validation_sd=("validation_auc", "std"),
        )
        .reset_index()
    )
    summary.to_csv(
        a.out / "results/metrics" / "learning_curve_summary.csv", index=False
    )
    for track, d in summary.groupby("track"):
        fig, ax = plt.subplots(figsize=(8, 5))
        x = d.n_train_mean.to_numpy()
        y = d.validation_mean.to_numpy()
        sd = d.validation_sd.fillna(0).to_numpy()
        ax.plot(x, d.train_mean, marker="o", label="Training ROC-AUC")
        ax.plot(x, y, marker="o", label="Validation ROC-AUC")
        ax.fill_between(
            x,
            np.maximum(0, y - sd),
            np.minimum(1, y + sd),
            alpha=0.18,
            label="±1 fold SD",
        )
        ax.set(
            xlabel="Mean training rows",
            ylabel="ROC-AUC",
            title=track.replace("_", " "),
            ylim=(0.0, 1.02),
        )
        ax.legend()
        fig.tight_layout()
        fig.savefig(a.out / "results/figures" / f"learning_curve_{track}.png", dpi=150)
        plt.close(fig)
    print(
        "Learning curves are exploratory; model selection uses the same CV folds. Fold SD is not a confidence interval. A plateau does not prove representativeness."
    )


def evaluate(a):
    """Score preselected models on the held-out model-development test set."""
    train, test = load_splits(a)
    winners = selected_models(a)
    rows = []
    predictions = []
    prior = train[TARGET].mean()
    y = test[TARGET]
    rows.append(
        dict(
            track="baseline",
            model="majority",
            subset="all",
            n=len(y),
            positive=int(y.sum()),
            **scores(y, np.full(len(y), int(prior >= 0.5)), np.full(len(y), prior)),
        )
    )
    fig, ax = plt.subplots(figsize=(7, 6))
    for track, info in winners.items():
        # Only load trusted model files created by stage 09.
        model = joblib.load(a.out / "results/models" / f"{track}.joblib")
        feats = info["features"]
        p = model.predict_proba(test[feats])[:, 1]
        pred = model.predict(test[feats])
        output = test[[DOMAIN, "group_id", "metadata_status", TARGET]].copy()
        output["track"] = track
        output["probability"] = p
        output["prediction"] = pred
        predictions.append(output)
        masks = {
            "all": np.ones(len(test), dtype=bool),
            "stronger_metadata": test.metadata_status.isin(GOOD_METADATA).to_numpy(),
        }
        if "measurement_www_fallback_used" in test:
            masks["no_www_fallback"] = (
                test.measurement_www_fallback_used.astype(str)
                .str.lower()
                .eq("false")
                .to_numpy()
            )
        for subset, mask in masks.items():
            if not mask.sum():
                continue
            rows.append(
                dict(
                    track=track,
                    model=info["model"],
                    subset=subset,
                    n=int(mask.sum()),
                    positive=int(y[mask].sum()),
                    **scores(y[mask], pred[mask], p[mask]),
                )
            )
        RocCurveDisplay.from_predictions(y, p, name=track, ax=ax)
        f, ax2 = plt.subplots(figsize=(5, 4))
        ConfusionMatrixDisplay.from_predictions(
            y, pred, labels=[0, 1], ax=ax2, colorbar=False
        )
        ax2.set_title(track.replace("_", " "))
        f.tight_layout()
        f.savefig(a.out / "results/figures" / f"confusion_{track}.png", dpi=150)
        plt.close(f)
    ax.plot([0, 1], [0, 1], "--", label="Chance")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(a.out / "results/figures" / "holdout_roc.png", dpi=150)
    plt.close(fig)
    results = pd.DataFrame(rows)
    results.to_csv(a.out / "results/metrics" / "holdout_metrics.csv", index=False)
    pd.concat(predictions, ignore_index=True).to_csv(
        a.out / "results/metrics" / "holdout_predictions.csv", index=False
    )
    print(
        results[results.subset.eq("all")][
            ["track", "model", "n", "accuracy", "balanced_accuracy", "f1", "roc_auc"]
        ].to_string(index=False)
    )
    print(
        "Do not tune models using holdout scores. Prior descriptive analysis of the full sample means this is not blind external validation."
    )
