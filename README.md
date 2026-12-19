# Predicting post-quantum TLS negotiation

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Izabe1aMk/pqc-readiness-analysis/blob/main/pqc-readiness.ipynb) · [Read the executed notebook](pqc-readiness.ipynb) · [Data guide](data/README.md) · [Reproduce the analysis](machine_learning/README.md)

**University Machine Learning course**

Project by [Izabe1aMk](https://github.com/Izabe1aMk) · Supervised by [Varazdat Avetisyan](https://www.linkedin.com/in/varazdat-avetisyan-phd-66346650/)

When a website negotiates a post-quantum key exchange, how much can we explain from the organization behind it? How much more do we learn from its hosting and certificate configuration?

**The infrastructure features carried most of the signal.** On 338 held-out domains, adding organization information to rank raised ROC AUC from 0.567 to 0.724. Adding infrastructure to rank reached 0.849. The combined random forest reached **0.872**. These are associations within one measurement snapshot. They cannot establish an organization’s migration policy.

## Start here

Open [Google Colab](https://colab.research.google.com/github/Izabe1aMk/pqc-readiness-analysis/blob/main/pqc-readiness.ipynb) and choose **Runtime → Run all**. Use a CPU runtime. No API key or live website collection is needed. The notebook includes rendered outputs for readers who prefer to follow the analysis on GitHub.

| Course requirement | Where to look |
|---|---|
| Data collection and understanding | Sections 1–2 · [Pilot and validation revisions](collection/pilot/) · [Scraping and sampling](collection/README.md) |
| Cleaning and preprocessing | Sections 3–4 · [Quality audit](machine_learning/06_data_quality.py) · [Grouped split](machine_learning/08_preprocessing.py) |
| EDA and feature engineering | Sections 5–6 · [Training patterns](machine_learning/07_eda.py) · [Feature definitions](machine_learning/common.py) |
| Training and evaluation | Sections 7–8 · [Candidate models](machine_learning/09_train_models.py) · [Learning curve](machine_learning/10_learning_curve.py) · [Holdout](machine_learning/11_model_evaluation.py) |
| Comparison and final model | Sections 9–10 · [Importance](machine_learning/12_feature_importance.py) · [Sensitivity](machine_learning/13_sensitivity_analysis.py) · [Errors](machine_learning/14_error_analysis.py) |

## From discovery to a labeled dataset

| Stage | Count | Decision |
|---|---:|---|
| Pilot | 32 | Test source formatting and label rules before scaling |
| Reviewed baseline | 200 | Retain organization evidence and refresh TLS measurements |
| Wikidata discovery | 5,658 | Identify additional records across ten sectors and five regions |
| Screening | 5,816 | Combine 5,616 eligible new hosts with the 200 original domains |
| Sample | 2,180 | Choose 1,980 additions with sector and region quotas |
| Measurement matches | 1,728 | Keep unmatched rows visible in the left join |
| Conclusive labels | 1,682 | Retain 1,110 positive and 572 classical observations |

We left 452 unmatched and 46 inconclusive outcomes unlabelled. Among the 320 unfilled sampling places, 311 came from telecommunications, energy and insurance. Adding unrelated websites would not resolve those gaps. [Inspect the quota report](data/full_snapshot_v2/sampling_shortages.csv).

## Published model comparison

The study used four stratified group folds on 1,344 training domains, five classifiers and four input sets. Each track's winner was selected by mean validation ROC AUC. Settings were fixed across tracks. No automated hyperparameter search was performed.

| Feature set | Selected classifier | Holdout ROC AUC | Balanced accuracy |
|---|---|---:|---:|
| Majority benchmark | Constant | 0.500 | 0.500 |
| Popularity rank | Gradient boosting | 0.567 | 0.495 |
| Rank + organization | Gradient boosting | 0.724 | 0.572 |
| Rank + infrastructure | Random forest | 0.849 | 0.794 |
| All nine inputs | Random forest | **0.872** | **0.806** |

![ROC curves on the original held-out domains](machine_learning/results/holdout_roc.png)

The original combined model identified 159 of 222 positives and incorrectly flagged 12 of 116 classical connections. [Holdout results](machine_learning/results/holdout_metrics.csv) · [Training-fold comparison](machine_learning/results/cv_model_comparison.csv) · [Advanced analyses](machine_learning/results/advanced_analysis/)

## How to interpret the result

- Infrastructure measurements come from the same snapshot as the outcome. The score describes observed negotiation under those conditions. It is neither a forecast nor an organization-wide security assessment.
- Grouping reduces overlap between linked domains, but organizations can share providers. Test a later snapshot and unseen providers before drawing broader conclusions.
- Sampling prioritizes available measurements. The positive fraction is unsuitable as a worldwide adoption estimate. Of the labeled rows, 1,035 have unresolved organizational metadata.
- Fresh runs may differ slightly with package versions. The table above always refers to the archived study. The notebook reports fresh scores separately.

## Repository guide

| Directory | Purpose |
|---|---|
| [collection](collection/) | Original pilot, versioned validators, discovery and integration code |
| [data](data/) | Archived expansion runs and the final measurement snapshot |
| [machine_learning](machine_learning/) | Stages 06–14, configuration, reproducibility instructions and results |
| [machine_learning/results](machine_learning/results/) | Published tables, figures, manifests and fitted pipelines |

**Sources** · [Wikidata](https://www.wikidata.org/) · Public organization websites · [MostlyRight TLS dataset](https://mostlyright.md/datasets/post-quantum-tls-readiness-of-top-1m-websites-2026). Third-party data remains subject to the source providers’ terms. No additional redistribution rights are asserted here.
