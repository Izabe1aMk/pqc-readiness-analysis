import joblib
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from src.config import (
    FEATURES,
    SEED,
    TARGET,
    cv_splits,
    digest,
    load_splits,
    pd,
    scores,
    write_json,
)
from src.modeling.data_preparation import preprocessor


def models():
    return {
        "majority_baseline": DummyClassifier(strategy="prior"),
        "logistic_regression": LogisticRegression(
            max_iter=2000, class_weight="balanced", random_state=SEED
        ),
        "decision_tree": DecisionTreeClassifier(
            max_depth=5, min_samples_leaf=8, class_weight="balanced", random_state=SEED
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            min_samples_leaf=3,
            class_weight="balanced",
            n_jobs=1,
            random_state=SEED,
        ),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=80, max_depth=2, learning_rate=0.05, random_state=SEED
        ),
    }


def make_model(name, features):
    return Pipeline(
        [("preprocess", preprocessor(features)), ("classifier", models()[name])]
    )


def train(a):
    """Compare fixed models on training folds only; refit each feature track's winner."""
    train, _ = load_splits(a)
    folds = cv_splits(train)
    rows = []
    winners = {}
    model_dir = a.out / "results/models"
    model_dir.mkdir(exist_ok=True)
    for track, features in FEATURES.items():
        for name in models():
            for i, (tr, va) in enumerate(folds, 1):
                model = make_model(name, features)
                x = train.iloc[tr]
                v = train.iloc[va]
                model.fit(x[features], x[TARGET])
                p = model.predict_proba(v[features])[:, 1]
                rows.append(
                    dict(
                        track=track,
                        model=name,
                        fold=i,
                        **scores(v[TARGET], model.predict(v[features]), p),
                    )
                )
        current = pd.DataFrame(rows)
        current = current[current.track == track]
        ranking = current.groupby("model").roc_auc.mean().sort_values(ascending=False)
        winner = ranking.index[0]
        model = make_model(winner, features)
        model.fit(train[features], train[TARGET])
        joblib.dump(model, model_dir / f"{track}.joblib")
        winners[track] = {
            "model": winner,
            "mean_cv_auc": float(ranking.iloc[0]),
            "features": features,
        }
        print(track, winner, "CV AUC", round(ranking.iloc[0], 4), flush=True)
    detail = pd.DataFrame(rows)
    detail.to_csv(a.out / "results/metrics" / "cv_fold_scores.csv", index=False)
    metrics = [
        "accuracy",
        "balanced_accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "average_precision",
    ]
    summary = detail.groupby(["track", "model"])[metrics].agg(["mean", "std"])
    summary.columns = ["_".join(c) for c in summary.columns]
    summary.reset_index().to_csv(
        a.out / "results/metrics" / "cv_model_comparison.csv", index=False
    )
    write_json(
        a.out / "results/manifests" / "model_selection.json",
        {
            "split_sha256": digest(a.out / "data/audit" / "split_assignments.csv"),
            "clean_sha256": digest(a.out / "data/processed" / "ml_dataset.csv"),
            "winners": winners,
        },
    )
    print("Models selected on training CV ROC-AUC; holdout not scored here.")
