PQC measurement snapshot migration — December 7, 2026

Extract both .py files into the existing expansion folder beside run_pipeline.py.
Keep all older scripts, outputs, and caches. This runner writes only to outputs/full_snapshot_v2.
Use the existing MOSTLYRIGHT_API_KEY environment variable; never share the key.

First run a smoke test:
python -u run_snapshot_v2.py --root "C:\Users\USER\Downloads\pqc_validator_v2" --contact "YOUR_EMAIL" --smoke

If the test returns valid matched rows from the pinned version, and you have sufficient remaining query allowance, run:
python -u run_snapshot_v2.py --root "C:\Users\USER\Downloads\pqc_validator_v2" --contact "YOUR_EMAIL" --max-new-lookups 6000

This uses the frozen full/discovered.csv and original validation_v5_reviewed.csv, no Wikidata calls. It measures original candidates and the eligible distinct discovery pool against the new snapshot, then samples by source membership only, scrapes and validates metadata, and prepares preliminary ML data. Cached successful HTML evidence can be reused; old TLS measurements cannot. Rerun the same command after interruption; already completed lookups are retained.

The supplied full discovery pool yields 5,816 eligible exact host strings including the original 200. At 20 hosts per request, 291 normal requests for the complete pool (292 including the separate five-domain smoke test); additional requests may be needed for pagination or retries. Check quota before a full run. No guarantee of 2,500 selected or 2,000 labeled observations. The new target pertains to the source's chosen effective endpoint (apex or www fallback); do not use fallback flags or other target-derived features as predictors. Source license is unspecified; resolve before redistributing source data.

Tests: syntax, catalog schema compatibility, actual pool sizing, synthetic cache and export validation. Authenticated live API and complete end-to-end run not tested.
