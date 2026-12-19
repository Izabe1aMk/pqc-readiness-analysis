# How the research pipeline evolved

[Project guide](../README.md) · [Frozen development tree](https://github.com/Izabe1aMk/pqc-readiness-analysis/tree/37f3702fd56d737905ba2f7903d67ca00dd07d8f)

The archive preserves the old reports’ file layout, 1,535 discovery checkpoints, intermediate caches and experimental scripts. It is a record of development. The active workflow uses the selected snapshot only. The PDFs retain the original analysis and historical paths, with updated covers.

## Website and metadata validation

| Phase | What changed and why | Evidence in the archived project |
|---|---|---|
| V1 | Check domain syntax, duplicate hosts and HTTPS responses. Reaching a page did not confirm its owner. | [Initial output](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/validation_results.csv). No separate V1 source file was present |
| V2 | Add title similarity, aliases and host comparisons. Parallel execution made repeated review more practical. | [Validator](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/validate_v2.py) · [Parallel version](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/validate_v2_parallel.py) |
| V3 | Cache independent source checks to reduce repeated lookups and distinguish unavailable evidence from disagreement. | [Validator](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/validate_v3.py) |
| V4 | Reconcile domains and Wikidata IDs. Flag ambiguous identity evidence. | [Validator](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/validate_v4.py) · [Identity review](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/v4_identity_review.csv) |
| V5 | Assess country, industry and identity separately. Retain unresolved cases and record manual decisions. | [Validator](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/validate_v5.py) · [Conflicts](https://github.com/Izabe1aMk/pqc-readiness-analysis/blob/37f3702fd56d737905ba2f7903d67ca00dd07d8f/collection/pilot/metadata_conflict_audit.csv) |
| Expansion | Use sector and region quotas after a 32-domain pilot and the 200-domain baseline. The test and medium runs overlap. | [Sampler](../src/collection/discovery.py) · [Validation](../src/collection/validation.py) |
| Snapshot V2 | Refresh observations under a single source version and remove stale probe fields before joining. | [Measurements](../src/collection/measurements.py) · [Integration](../src/collection/integration.py) |

## Where the old scripts went

- Discovery and sampling (01–02) share one module. Website evidence and identity checks (03–04) share another.
- The final snapshot runner, measurement export and dataset assembly replace the preliminary stage 05 table. The archived pilot collectors refer to other snapshots.
- Cleaning and preprocessing (06 and 08) share [data preparation](../src/modeling/data_preparation.py). [EDA](../src/modeling/eda.py) and [training](../src/modeling/training.py) remain independent.
- Learning curves and holdout scoring (10–11) share [evaluation](../src/modeling/evaluation.py). Importance, sensitivity and errors (12–14) share [diagnostics](../src/modeling/diagnostics.py).
- [Configuration](../src/config.py) owns feature definitions, seed, group rules and split checks. [run.py](../run.py) is the single entry point.

The notebook replays the saved source-membership flags and website evidence. Its historical pilot tables are read from a frozen revision. The extended experiments can be rebuilt from the final cell. Keeping the original training row order matters because seeded bootstrap draws select row positions.

## Live collection

Use only when a new data collection is intended. Respect source terms, robots rules and request limits. Set MOSTLYRIGHT_API_KEY privately in your environment and supply a valid research contact. Replace CONTACT with that address.

```bash
python run.py --stage collect --contact CONTACT --smoke --out local-runs/refresh
python run.py --stage collect --contact CONTACT --max-new-lookups 200 --out local-runs/refresh
```

The smoke mode checks up to five domains. With a limited budget repeat the second command until coverage screening finishes. The default uses the frozen pool. Add `--discover` in a new workspace for fresh Wikidata queries. Website checks begin only after screening. Each workspace isolates source-version checks and cached responses. Never mix versions or commit credentials.

The completed input is `local-runs/refresh/collection/integrated_dataset.csv`. To analyze it, run `python run.py --stage all --input local-runs/refresh/collection/integrated_dataset.csv --out local-runs/new-study`. The original snapshot tests and report numbers apply only to the original input.
