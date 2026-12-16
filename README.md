# PQC readiness analysis

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Izabe1aMk/pqc-readiness-analysis/blob/main/pqc-readiness.ipynb) · [View the notebook on GitHub](pqc-readiness.ipynb)

How much can hosting, certificate and organization data tell us about whether a website negotiated post-quantum key exchange? This project follows 2,180 candidate domains from measurement validation through model evaluation.

## Run the analysis

Open the notebook in Colab and select **Runtime → Run all**. A CPU runtime is sufficient. No API key is needed.

1. **Data collection and understanding** — retrieve the archived candidate and TLS tables, reproduce the domain join and examine coverage.
2. **Cleaning and preprocessing** — rerun the quality audit, verify the grouped split and inspect the training-only transformations.
3. **Exploratory analysis and feature engineering** — visualize training coverage and build four feature sets.
4. **Training and evaluation** — compare five classifiers across four grouped folds per feature set, then evaluate each winner on the holdout.
5. **Model comparison and final model** — compare test metrics and demonstrate a prediction with the pipeline selected by training-fold ROC AUC.

The notebook uses archived learning curves, permutation importance and sensitivity analyses for additional context. The table below reports the original run.

| Published snapshot | Result |
| --- | ---: |
| Labeled domains | 1,682 |
| Unknown outcomes excluded | 498 |
| Training / held-out domains | 1,344 / 338 |
| Combined random forest ROC AUC | 0.8719 |
| Combined random forest balanced accuracy | 0.8064 |

The outcome describes observed TLS negotiation at measurement time. It cannot establish organization-wide readiness. The notebook shows fresh scores beside the archived ROC AUC values so readers can see any variation.

## Project files

- [Integrated snapshot](outputs/full_snapshot_v2/pqc_integrated_200.csv) and [collection code](collect_pqc_api_v2.py)
- [Training and evaluation scripts](machine_learning/) and [saved results](machine_learning/results/)
- [Feature importance, sensitivity and error analysis](machine_learning/results/advanced_analysis/)

## Original PQC Validator V2 instructions
Input: validation_results.csv (original V1 results). Output: validation_v2.csv (already generated offline).

Open this folder in VS Code and run in the terminal:

    python -m pip install -r requirements.txt
    python validate_v2.py --independent --limit 5

If the test succeeds:

    python validate_v2.py --independent

To retry source errors:

    python validate_v2.py --independent --retry-errors

The offline stage uses V1 metadata, not new homepage requests. The independent stage queries Wikidata for a matching English label/alias and official website (P856). It saves results after each observation and resumes on the next run. It stops on source errors. No match does not mean an organization is invalid. Wikidata is secondary, editable evidence, not proof of official ownership, sector, country or PQC support. Manually review uncertain results against official registries. V2 does not retry homepage requests, bypass blocks or perform PQC probing. Similarity is a heuristic, not a probability. Alias candidates are unverified hypotheses. Original data is retained. Do not use validation results as PQC labels.
