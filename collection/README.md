# Collection and validation

[Project overview](../README.md) · [Data guide](../data/README.md)

## How the evidence evolved

The [pilot archive](pilot/) preserves the original working filenames and scripts together. Its 32-domain test and 200-domain baseline overlap. Do not append their rows to the final study.

| Stage | Evidence and decision |
|---|---|
| [Initial checks](pilot/validation_results.csv) | Domain syntax, duplicates, page responses and URL evidence |
| [V2](pilot/validate_v2.py) and [V3](pilot/validate_v3.py) | Reassess names and redirects, compare independent evidence and cache lookups |
| [V4](pilot/validate_v4.py) | Reconcile domain matches and Wikidata identifiers. [Review queue](pilot/v4_identity_review.csv) |
| [V5](pilot/validate_v5.py) | Separate country, sector and identity judgments. [Conflict audit](pilot/metadata_conflict_audit.csv) and [reviewed baseline](pilot/validation_v5_reviewed.csv) |
| [Measurement pilot](pilot/pqc_pilot_integrated.csv) | Check measurement schema and conclusive outcomes before expanding |

## Expansion workflow

1. [Discover candidates](expansion/01_discover_candidates.py) using bounded queries by organization class, country and website. Preserve checkpoints and limit repeated requests.
2. [Screen](expansion/run_snapshot_v2.py) domain membership against one source version. Remove reviewed exclusions and duplicate hosts. [Sample](expansion/02_sample_candidates.py) with 46 places per sector–region cell. Prefer coverage, then countries with fewer representatives. Fixed seed 42 resolves the initial order.
3. [Collect HTML evidence](expansion/03_validate_websites.py) with robots checks, bounded responses, redirect restrictions and caching. Parse titles, headings, Open Graph fields and structured names. No page scripts run.
4. [Validate identity](expansion/04_validate_metadata.py) using normalized phrases with legal suffix handling. A name match does not independently validate the country or industry. Keep uncertain metadata visible.
5. [Integrate TLS observations](expansion/collect_pqc_snapshot_v2.py) by hostname. The [preliminary export](expansion/05_prepare_dataset.py) precedes the final feature design. Stage 06 starts from the integrated file so it can audit missing outcomes.

## Replay and refresh

For grading, use [Colab](https://colab.research.google.com/github/Izabe1aMk/pqc-readiness-analysis/blob/main/pqc-readiness.ipynb) to replay stored records. No external sites need to be scraped again.

The live scripts are research provenance. The early [run pipeline](expansion/run_pipeline.py) and [snapshot runner](expansion/run_snapshot_v2.py) target different measurement histories. Keep versions separate. A refresh requires source permission, an appropriate contact and the MOSTLYRIGHT_API_KEY environment variable for uncached queries. Never commit a key. Work in a separate copy because collection stages write to data/. Older installation notes in the expansion folder describe the historical package layout.
