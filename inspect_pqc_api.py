import requests
import json

url = (
    "https://mostlyright.md/api/v2/public/datasets/"
    "post-quantum-tls-readiness-of-top-1m-websites-2026"
)

response = requests.get(url, timeout=30)

print("Status code:", response.status_code)
print("Final URL:", response.url)

response.raise_for_status()

dataset = response.json()

print("\nJSON structure:")
print(json.dumps(dataset, indent=2, ensure_ascii=False))

if isinstance(dataset, dict):
    print("\nAvailable keys:")
    print(list(dataset.keys()))