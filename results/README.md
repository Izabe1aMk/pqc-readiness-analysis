# Reading the results

[Project](../README.md) · [Dataset](../data/README.md) · [Executed Colab notebook](../pqc-readiness.ipynb) · [Metric tables](metrics/) · [All figures](figures/)

The notebook generates the charts prefixed with `guide_`. Its export includes all 17 notebook figures. The remaining figures here come from the offline Python stages. The training analyses use 1,344 domains. Holdout evaluation uses 338 others.

## 1. Which features move together?

![Spearman correlations of numeric fields with each other and the outcome](figures/guide_correlation.png)

The negative relationship between Tranco rank and PQC (−0.160) is modest. Popular sites have smaller rank numbers. Certificate key size depends on the key algorithm, so its association cannot be interpreted as a rule about cryptographic strength.

![Bias-adjusted Cramér’s V for categorical variables](figures/guide_associations.png)

The diagonal compares each variable with itself. Read the last column to compare features with the outcome. Provider has the strongest individual categorical association here (0.546). Country and region almost duplicate one another (0.992). Cramér’s V measures strength without a positive or negative direction. It is on a different scale from Spearman correlation.

## 2. Was the model choice stable?

![Four grouped validation scores and their means for each winning classifier](figures/guide_stability.png)

Each dot is a validation fold. Each diamond is the mean. The combined and infrastructure models perform similarly enough that small fold differences matter. [All 80 scores](metrics/cv_fold_scores.csv)

![Training and validation curves for the combined model](figures/learning_curve_combined_association.png)

The last step raised mean validation AUC from about 0.904 to 0.906. This supports targeting underrepresented groups in future collection. It cannot show that more data would never help.

## 3. Where does the classifier fail?

![Precision–recall curves and observed class histograms of scores](figures/guide_tradeoffs.png)

The dotted horizontal line on the left marks positive prevalence. On the right, the dashed cutoff separates positive from classical predictions. Positive sites left of the cutoff are misses. Classical sites to the right are false alarms. We kept the default operating point throughout holdout evaluation.

![Confusion matrix for the combined random forest](figures/confusion_combined_association.png)

Of 116 classical observations, 104 were recognized correctly and 12 were flagged as positive. Of 222 positives, 159 were detected and 63 were missed. [Individual errors](metrics/holdout_error_rows.csv) · [Subgroup counts](metrics/subgroup_error_metrics.csv)

## 4. How dependent is the model on provider information?

![Permutation importance for individual fields and joint feature groups](figures/importance_combined_association.png)

Shuffling provider reduced mean validation AUC by 0.185. Shuffling the complete infrastructure block reduced it by 0.342. These effects overlap and should not be added.

![Validation sensitivity under different inputs and metadata restrictions](figures/guide_sensitivity.png)

Compare rows **within one column** so the evaluated population stays the same. Removing provider and retraining reduced AUC from 0.906 to 0.855 on all validation rows. Retraining lets the classifier adapt to the missing signal, while permutation measures dependence in the already fitted model. The columns describe different subsets, so their differences cannot establish a causal effect.

[Importance data](metrics/permutation_importance_summary.csv) · [Sensitivity data](metrics/sensitivity_summary.csv) · [Study manifests](manifests/)
