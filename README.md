# PQC Validator V2
Input: validation_results.csv (original V1 results). Output: validation_v2.csv (already generated offline).

Open this folder in VS Code and run in the terminal:

    python -m pip install -r requirements.txt
    python validate_v2.py --independent --limit 5

If the test succeeds:

    python validate_v2.py --independent

To retry source errors:

    python validate_v2.py --independent --retry-errors

The offline stage uses V1 metadata, not new homepage requests. The independent stage queries Wikidata for a matching English label/alias and official website (P856). It saves results after each observation and resumes on the next run. It stops on source errors. No match does not mean an organization is invalid. Wikidata is secondary, editable evidence, not proof of official ownership, sector, country or PQC support. Manually review uncertain results against official registries. V2 does not retry homepage requests, bypass blocks or perform PQC probing. Similarity is a heuristic, not a probability. Alias candidates are unverified hypotheses. Original data is retained. Do not use validation results as PQC labels.
