# Predicting post-quantum TLS negotiation

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Izabe1aMk/pqc-readiness-analysis/blob/main/pqc-readiness.ipynb) · [Read the executed notebook](pqc-readiness.ipynb) · [Research report](docs/research_report.pdf) · [Development history](docs/development_history.md)

**University Machine Learning course** · [Izabe1aMk](https://github.com/Izabe1aMk) · Supervisor [Varazdat Avetisyan](https://www.linkedin.com/in/varazdat-avetisyan-phd-66346650/)

Can we predict which websites negotiated a hybrid post-quantum key exchange? We compared the information in site popularity, organizational characteristics and hosting infrastructure on a frozen TLS snapshot.

**Infrastructure contributed most of the predictive signal.** On 338 held-out domains, the combined random forest achieved **0.872 ROC AUC**. A website can share its edge provider with thousands of others. A measurement describes one connection and cannot establish an organization’s internal security policy.

![Combined random forest on 338 held-out domains. 93 percent precision and 71.6 percent recall.](results/figures/guide_scorecard.png)

**What the scores mean.** The model flagged 171 sites as positive and got 159 right. It missed 63 of the 222 actual positive cases. The strong precision and lower recall describe different risks.

[Explore the charts](results/README.md) · [See example records](data/README.md) · [Run locally](#reproduce-the-study-locally)

## Start here

| Goal | Start with |
|---|---|
| Follow the course project without installing anything | [Open Colab](https://colab.research.google.com/github/Izabe1aMk/pqc-readiness-analysis/blob/main/pqc-readiness.ipynb) and choose **Runtime → Run all** on CPU |
| Understand the sample and nine inputs | [Data guide](data/README.md) and [dataset documentation](docs/dataset_documentation.pdf) |
| Review the algorithms | [Collection](src/collection/) and [modeling](src/modeling/) |
| Inspect the evidence | [Visual guide](results/README.md) · [Metrics](results/metrics/) · [Manifests](results/manifests/) · [Models](results/models/) |
| Trace the five validators and earlier experiments | [Development history](docs/development_history.md) · [Original technical report](docs/technical_documentation.pdf) |

## How 5,816 screened domains became 1,682 labeled rows

![From 5,816 screened domains to 2,180 sampled, 1,728 matched and 1,682 labeled](results/figures/guide_pipeline.png)

We screened 200 existing sites and 5,616 eligible additions. The quota sampler selected 1,980 additions across ten sectors and five regions. We retained all 2,180 candidates through the measurement join. Of these, 452 were absent from the source and 46 matched without a conclusive outcome. We kept unknowns separate from classical connections.

The labeled sample contains **1,110 positive and 572 classical** outcomes. Of the 320 unfilled quota places, 311 were in telecommunications, energy and insurance. Coverage-first sampling limits generalization to other websites.

## Model comparison

We used 1,344 training domains for selection and 338 for evaluation. Models had fixed hyperparameters. Transformations were fitted within the training folds. The negotiated group and other fields used to construct labels were excluded from the nine predictors.

| Inputs | Selected model | Holdout ROC AUC | Balanced accuracy |
|---|---|---:|---:|
| Majority benchmark | Constant | 0.500 | 0.500 |
| Popularity rank | Gradient boosting | 0.567 | 0.495 |
| Rank + organization | Gradient boosting | 0.724 | 0.572 |
| Rank + infrastructure | Random forest | 0.849 | 0.794 |
| All nine features | Random forest | **0.872** | **0.806** |

### How the classifier was chosen

![Matrix of validation AUC for five classifiers across four feature sets](results/figures/guide_validation.png)

Each cell averages four training folds. The combined random forest ranked first at 0.906. Its 0.872 in the table above comes from a separate holdout. The organization and infrastructure tracks each include rank.

### What changed with the feature set?

![Holdout comparison across six metrics and five feature sets](results/figures/guide_comparison.png)

The majority baseline reaches perfect recall by always predicting PQC. Its balanced accuracy of 0.500 shows why recall alone would reward a model that misses every classical connection.

[Holdout scores](results/metrics/holdout_metrics.csv) · [Validation comparison](results/metrics/cv_model_comparison.csv) · [Subgroup errors](results/metrics/subgroup_error_metrics.csv)

**Limits.** The predictors and outcomes describe the same snapshot. Grouping reduces overlap between related sites, but providers can span groups and 1,035 labeled domains have unresolved organization metadata. Future evaluation should separate time periods and providers.

## Reproduce the study locally

Use Python 3.11 in a virtual environment. Run these commands from the repository root. The notebook can be viewed without running them.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python run.py --stage all
```

Once dependencies and the checkout are present, the default workflow runs offline. New files go to `local-runs/course/` with the same data and results subfolders as the published study. Use the same `--out` directory across stages. Only load model files from a trusted run.

| Stage | Action | Requires |
|---|---|---|
| `prepare` | Audit labels, clean values and split related domains together | [Integrated observations](data/processed/integrated_dataset.csv) |
| `eda` | Summarize coverage, class balance, sectors, regions and providers | prepare |
| `train` | Fit five candidates per feature set using four grouped folds | prepare |
| `evaluate` | Build learning curves and score held-out domains | train |
| `diagnostics` | Estimate permutation importance, sensitivity and subgroup errors | evaluate |
| `all` | Run the five stages above in order | Frozen input |
| `collect` | Explicit live refresh, separate from model fitting | [Collection instructions](docs/development_history.md#live-collection) |

For example, run `python run.py --stage prepare` to inspect the audit before fitting. The technical PDF describes the original implementation. These commands replace its numbered scripts.

**Sources.** [Wikidata](https://www.wikidata.org/), public website metadata and [MostlyRight TLS measurements](https://mostlyright.md/datasets/post-quantum-tls-readiness-of-top-1m-websites-2026). The measurement source lists its license as “Not stated.” Confirm redistribution rights with the provider before republishing data. No new license is granted here.
