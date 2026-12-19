# Data guide

[Project](../README.md) · [Collection](../collection/README.md) · [Analysis](../machine_learning/README.md)

Use [full_snapshot_v2](full_snapshot_v2/) for the study. Files ending in _200 retain historical names. Always inspect row counts. Earlier [test](test/), [medium](medium/) and [full discovery](full/) folders contain overlapping development runs and caches. Never concatenate them.

| Table | Grain and use |
|---|---|
| [Discovery](full_snapshot_v2/discovered.csv) | One discovered candidate record. A hostname can appear across groups |
| [Screening](full_snapshot_v2/coverage_screening_input.csv) | One eligible domain including the baseline |
| [Sample](full_snapshot_v2/sampled.csv) | One selected addition with source membership |
| [Website evidence](full_snapshot_v2/website_evidence.csv) | Response status and extracted page evidence |
| [Metadata audit](full_snapshot_v2/metadata_review.csv) | Identity evidence distinct from country and sector claims |
| [Expanded candidates](full_snapshot_v2/expanded_candidates.csv) | Baseline plus sampled additions before the final TLS join |
| [Measurements](full_snapshot_v2/pqc_measurements_200.csv) | One matching host and its recorded TLS fields |
| [Integrated input](full_snapshot_v2/pqc_integrated_200.csv) | 2,180 rows including unknown outcomes |
| [Clean labels](../machine_learning/results/clean_labeled.csv) | 1,682 conclusive outcomes with group IDs |

## Field dictionary

| Fields | Meaning |
|---|---|
| official_domain_candidate, sample_id | Join and record identifiers, excluded from training |
| group_id | Links exact host, Wikidata or normalized name evidence for splitting |
| sector, country, region | Organization descriptors, with uncertainty tracked separately in metadata_status |
| measurement_tranco_rank | Site popularity rank. Invalid ranks become missing |
| measurement_edge_provider | Detected hosting or network edge provider |
| measurement_cert_key_alg, measurement_cert_key_bits | Certificate authentication key type and size |
| measurement_cert_issuer_org, measurement_cert_validity_days | Issuer and certificate lifetime |
| measurement_lookup_status, measurement_status | Coverage and probe state, excluded from inputs |
| measurement_pqc_kex_supported, measurement_pqc_posture, measurement_negotiated_group | Label evidence, excluded to prevent leakage |
| observed_pqc_negotiation | 1 for observed hybrid PQC, 0 for conclusive classical negotiation, blank for unknown |

A failed observation or inconsistent evidence cannot supply a negative label. The [audit](../machine_learning/results/quality_summary.json) records the source version, input digest and exclusions. The [manifest](../machine_learning/results/split_manifest.json) records checksums and group boundaries. Treat all source data under the original providers’ terms.
