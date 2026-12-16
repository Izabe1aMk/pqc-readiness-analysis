import os
import requests
import json
import pandas as pd

df = pd.read_csv("pqc_pilot_32.csv")

domain = df["official_domain_candidate"].iloc[0]

table_id = "97ddd5fe-690b-4717-b360-1c879c593405"

url = f"https://mostlyright.md/api/v2/public/tables/{table_id}/query"

headers = {
    "x-api-key": os.environ["MOSTLYRIGHT_API_KEY"],
    "Content-Type": "application/json"
}

payload = {
    "columns": [
        "host",
        "status",
        "pqc_posture",
        "pqc_kex_supported",
        "tls_version",
        "negotiated_group",
        "edge_provider",
        "probed_at"
    ],
    "filters": [
        {
            "column": "host",
            "operator": "eq",
            "value": domain
        }
    ],
    "limit": 5
}

response = requests.post(
    url,
    headers=headers,
    json=payload,
    timeout=60
)

print("Requested domain:", domain)
print("Status code:", response.status_code)
print(json.dumps(response.json(), indent=2))