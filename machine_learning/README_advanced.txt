PQC advanced analysis (stages 12–14)
====================================
Extract the three Python files into your existing machine_learning folder.
Keep common.py, stages 06–11, the integrated CSV and results/ unchanged.

PowerShell, inside machine_learning:
  python -u 12_feature_importance.py
  python -u 13_sensitivity_analysis.py
  python -u 14_error_analysis.py

All use the existing common.py CLI options (--root, --input, --out), data,
split manifest and selected model configuration. Stage 14 also checks
holdout_predictions.csv against holdout_metrics.csv. No API or scraping.
Output is written to results/advanced_analysis, not the existing stage 06–11 outputs.
The two CV scripts refit temporary models only; they do not change saved models.

12: permutation importance of raw input features, 10 permutations per fold,
4 group-aware training CV folds, with joint country/region and infrastructure
permutations. Mean AUC decrease and between-fold SD, not confidence intervals.
Marginal permutations may generate implausible combinations. Joint and single
importance are not additive or causal.

13: compare the fixed combined-model estimator across full training, stronger
metadata, conflict exclusion, no-www-fallback restriction, provider ablation,
feature tracks, and three group-aware random controls approximately matched
in training row count to the stronger metadata subset. Compare on the same
validation subset and fold. Stronger evidence is not full verification; the
size control does not match class/sector composition. No-www-fallback selection
is outcome-dependent and cannot establish independent apex-only prediction.
The integrated CSV lacks separate apex-specific infrastructure features.

14: analyze existing holdout errors by sector, country, region, provider,
metadata, fallback and sector-region. Groups with n<20 or either class<5
are flagged; undefined metrics are blank. Do not tune on these results.
Unrecognized provider is not proof of no CDN.

Key outputs to share:
  permutation_importance_summary.csv
  permutation_importance_folds.csv
  sensitivity_summary.csv
  sensitivity_paired_folds.csv
  subgroup_error_metrics.csv

All CV analyses are exploratory because stage 09 selected models on these folds.
Same-snapshot infrastructure fields support association analysis, not causal
or prospective claims. No extra dependencies beyond the original ML package.
