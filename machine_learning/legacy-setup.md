# PQC machine learning pipeline

This package contains six executable Python stages, a shared helper, and a runner. It uses the collected December 3–7, 2026 snapshot; it does not make network requests or change the collection outputs. No source data or API key is included.

## Install on Windows PowerShell

Download `pqc_machine_learning.zip` into Downloads, then run:

```powershell
cd "$HOME\Downloads\pqc_validator_v2"
Expand-Archive -Path "$HOME\Downloads\pqc_machine_learning.zip" -DestinationPath . -Force
cd machine_learning
python -m pip install pandas numpy matplotlib scikit-learn scipy joblib
```

Default input: `pqc_validator_v2/outputs/full_snapshot_v2/pqc_integrated_200.csv` (2,180 rows in the supplied copy). Use the main output folder, not `coverage_preflight` or an earlier snapshot. If the actual file has a different name, pass `--input "C:\path\to\file.csv"` to every stage or the runner. `--root` can override the project root; `--out` can choose a new results directory. Keep all package scripts together.

## Run in order (or use the runner)

```powershell
python -u 06_data_quality.py
python -u 07_eda.py
python -u 08_preprocessing.py
python -u 09_train_models.py
python -u 10_learning_curve.py
python -u 11_model_evaluation.py
```

Alternatively, `python -u run_ml.py` runs the six stages in order. Do not run both methods unnecessarily. No Mostly Right API key or credits are needed.

## Outputs under machine_learning/results

- 06: `quality_summary.json`, `quality_audit_all.csv`, `clean_labeled.csv`, `excluded_rows.csv`, `missing_values.csv`. Unknown outcomes remain excluded; inconsistent records and duplicate domains are flagged. Metadata review statuses remain separate from measurement quality.
- 07: EDA tables and PNG charts for sectors, regions, country, sector-region cells, CDN providers, metadata and measurement completeness. Rates are descriptive for the collected sample.
- 08: `split_assignments.csv`, `split_manifest.json`. Group-aware, approximately 80/20 stratified split. Encoding, imputation and scaling are fitted within each training fold (not before the split).
- 09: `cv_fold_scores.csv`, `cv_model_comparison.csv`, `model_selection.json`, fitted models in `models/`. Four group-aware CV folds; majority baseline, logistic regression, decision tree, random forest and gradient boosting. Highest mean CV ROC-AUC wins within each feature track. Load only your own trusted joblib files.
- 10: `learning_curve_summary.csv`, `learning_curve_folds.csv`, four learning-curve PNG charts. Fractions 20, 40, 60, 80 and 100 percent of each training fold; nested groups with fixed validation folds. Variation is fold standard deviation, not confidence intervals. The curves reuse model-selection folds and are exploratory.
- 11: `holdout_metrics.csv`, `holdout_predictions.csv`, ROC chart and confusion matrices. Includes descriptive sensitivity results on the stronger-metadata and no-www-fallback subsets of the test set. Do not tune based on holdout results.

## Interpretation and limitations

Four explicit feature tracks: rank-only, rank plus claimed sector/country/region, rank plus CDN/certificate properties, and combined. Only these allowlisted fields enter the models; target-derived TLS group, PQC status, fallback flag, identifiers, metadata statuses and TLS version are not model inputs. CDN/certificate fields come from the winning endpoint, whose selection may depend on PQC outcome, so the two infrastructure tracks are contemporaneous association analyses, not leakage-free prospective predictions. The no-fallback subset is a sensitivity analysis, not proof that selection bias is removed. Unrecognized provider is not proof of no CDN. Organization metadata remains provisional; stronger-metadata status is not full verification. Related groups are linked using exact normalized names, QIDs and exact hosts (ignoring www); subsidiary ownership and shared infrastructure cannot be fully resolved. Earlier whole-sample descriptive analysis means the held-out set is not a genuinely blind external validation. The sample is quota-based and measurement-source-dependent; do not infer global adoption or causality. Learning-curve saturation alone does not establish adequate subgroup coverage. The source redistribution license remains unspecified: do not publicly redistribute source-derived data without checking rights.

## Verification

Tested all six stages on the uploaded 2,180-row integrated CSV in Python 3.13 / scikit-learn 1.8.0. Stage 06 retained 1,682 labels (1,110 positive and 572 classical); the split was 1,344 training rows and 338 held-out rows. Stages 06–10 completed in one invocation; stage 11 was run separately after the test environment's command timeout. Windows execution and other library versions have not been independently tested. The supplied scripts are designed for Python 3.11+ and the minimum dependencies in requirements.txt.
