# Reproducing the models

[Overview](../README.md) · [Input data](../data/README.md) · [Executed notebook](../pqc-readiness.ipynb)

## Local run

From the repository root, use a clean Python environment. Outputs go to an ignored working directory so the archive remains intact.

```bash
python -m pip install -r requirements.txt
python machine_learning/run_ml.py --out local-runs/course
python machine_learning/12_feature_importance.py --out local-runs/course
python machine_learning/13_sensitivity_analysis.py --out local-runs/course
python machine_learning/14_error_analysis.py --out local-runs/course
```

The first command after installation runs stages 06–11. The remaining commands reuse that run’s manifest and predictions. Only load models created by a trusted run. No API calls are needed after dependencies and the repository are available.

## Evidence by stage

| Stage | What to inspect |
|---|---|
| 06 | [Exclusion reasons](results/quality_summary.json) and [missingness](results/missing_values.csv) |
| 07 | [Sector coverage](results/coverage_sector.png) and [provider summaries](results/eda_provider.csv) |
| 08 | [Split manifest](results/split_manifest.json) with separate group IDs. Imputation, encoding and scaling are fold-local |
| 09 | [Training folds](results/cv_fold_scores.csv) and [winners](results/model_selection.json). Five classifiers × four feature sets × four folds |
| 10 | [Learning curves](results/learning_curve_summary.csv) at five training fractions. The folds were also used for selection |
| 11 | [Holdout scores](results/holdout_metrics.csv) and [predictions](results/holdout_predictions.csv) |
| 12 | [Permutation importance](results/advanced_analysis/permutation_importance_summary.csv) with joint and individual permutations |
| 13 | [Sensitivity checks](results/advanced_analysis/sensitivity_summary.csv) varying provider information, metadata restrictions, sample size and www fallback |
| 14 | [Subgroup errors](results/advanced_analysis/subgroup_error_metrics.csv) with flags for small groups |

The published results directory is the reference run. The notebook downloads the original commit and uses its original paths. Fresh library versions may change group allocation or fitted scores. The notebook reuses the saved holdout split and shows fresh scores beside the reference. Repeated validation analyses are exploratory.
