# Data guide

[Project](../README.md) · [Detailed data dictionary](../docs/dataset_documentation.pdf) · [Validation history](../docs/development_history.md)

The final study uses one source version. Begin with [integrated_dataset.csv](processed/integrated_dataset.csv) to audit all 2,180 candidates. Use [ml_dataset.csv](processed/ml_dataset.csv) with [split_assignments.csv](audit/split_assignments.csv) for the 1,682 labeled domains. Keep the original row order for reproducible seeded training.

## Read a real record

These four rows illustrate the different outcomes. The index is zero-based, as in pandas. Each label refers to one archived observation, so it may differ from what a site negotiates today.

| Index | Domain | Sector | Country | Observation | Label |
|---:|---|---|---|---|---:|
| 0 | jpmorganchase.com | Banking and finance | United States | PQC | 1 |
| 9 | sbi.co.in | Banking and finance | India | Classical | 0 |
| 257 | bankofmaharashtra.in | Banking and finance | India | Inconclusive | — |
| 15 | bancogalicia.com | Banking and finance | Argentina | No match | — |

A dash means the target is unknown. Both types of unknowns stay in the integrated table so the coverage calculations include them.

## Where did the sample fall short?

![Actual additions for each sector and region with a quota of 46](../results/figures/guide_sampling.png)

Thirty-eight of 50 cells reached the target. For example, energy added only two candidates in Africa and the Middle East, compared with 46 in Europe. These counts exclude the original 200 domains.

## Which observations have usable evidence?

![Percentage of candidates with usable labels by sector, alongside missing feature percentages on labeled domains](../results/figures/guide_coverage.png)

Education had usable labels for **245 of 250** candidates. Technology had **115 of 245**. This difference concerns coverage. Among those 115 labeled technology sites, 95 negotiated PQC. The 130 unknown cases prevent us from applying that rate to all 245 sites.

Edge provider is missing for about 57% of labeled domains. We preserve this as an unknown category. A blank field does not prove the website lacks an edge provider.

## Files by purpose

| Folder | Contents |
|---|---|
| [sources](sources/) | [Reviewed baseline](sources/reviewed_baseline.csv), [discovery](sources/discovered_organizations.csv), [screen](sources/screened_domains.csv), [sample](sources/sampled_organizations.csv), [website evidence](sources/website_evidence.csv) and [TLS measurements](sources/tls_measurements.csv) |
| [processed](processed/) | [Expanded candidates](processed/expanded_candidates.csv), integrated observations and labeled modeling table |
| [audit](audit/) | [Source membership](audit/source_membership.csv), [quota gaps](audit/sampling_shortages.csv), [manual exclusions](audit/excluded_candidates.csv), [metadata decisions](audit/metadata_validation.csv), [quality flags](audit/quality_audit_all.csv), [excluded rows](audit/excluded_rows.csv), [missing values](audit/missing_values.csv) and partition assignments |

The baseline and expanded candidates retain historical fields for traceability. Only the final measurement join supplies labels. The membership file contains coverage flags for replaying selection without distributing the complete lookup cache.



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

A failed observation or inconsistent evidence cannot supply a negative label. The [audit](../results/manifests/quality_summary.json) records the source version, input digest and exclusions. The [manifest](../results/manifests/split_manifest.json) records checksums and group boundaries. Treat all source data under the original providers’ terms.
