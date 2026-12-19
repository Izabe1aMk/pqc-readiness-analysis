
import os
import requests
import pandas as pd
import time

TABLE_ID = "97ddd5fe-690b-4717-b360-1c879c593405"

URL = (
    f"https://mostlyright.md/api/v2/public/"
    f"tables/{TABLE_ID}/query"
)

headers = {
    "x-api-key": os.environ["MOSTLYRIGHT_API_KEY"]
}

df = pd.read_csv("pqc_pilot_32.csv")

domains = (
    df["official_domain_candidate"]
    .dropna()
    .str.strip()
    .str.lower()
    .unique()
    .tolist()
)

columns = [
    "host",
    "status",
    "pqc_posture",
    "pqc_kex_supported",
    "tls_version",
    "negotiated_group",
    "edge_provider",
    "is_cdn_fronted",
    "tranco_rank",
    "rank_tier",
    "cert_key_alg",
    "cert_key_bits",
    "cert_sig_alg",
    "cert_issuer_org",
    "cert_validity_days",
    "cert_verified",
    "cert_pqc_sig",
    "split_client_hello_bug",
    "probed_at",
    "openssl_version"
]

results = []
batch_size = 20

for i in range(0, len(domains), batch_size):

    batch = domains[i:i + batch_size]

    payload = {
        "columns": columns,
        "filters": [
            {
                "column": "host",
                "operator": "in",
                "value": batch
            }
        ],
        "limit": 100
    }

    while True:
        response = requests.post(
            URL,
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()
        data = response.json()

        for row in data["rows"]:
            row["source_version_id"] = data["table"]["version_id"]
            row["source_url"] = data["citation"]["dataset_url"]
            results.append(row)

        pd.DataFrame(results).to_csv(
            "pqc_measurements.csv",
            index=False
        )

        cursor = data.get("next_cursor")

        if not cursor:
            break

        payload["cursor"] = cursor
        time.sleep(2)

    print(
        f"Processed {min(i + batch_size, len(domains))}"
        f"/{len(domains)} domains"
    )

    time.sleep(2)

measurements = pd.DataFrame(results)

print("\nRequested domains:", len(domains))
print("Returned observations:", len(measurements))

if not measurements.empty:
    print("\nPQC posture distribution:")
    print(measurements["pqc_posture"].value_counts())

    missing = set(domains) - set(measurements["host"])

    print("\nUnmatched domains:", len(missing))
    print(sorted(missing))

print("\nSaved pqc_measurements.csv")
