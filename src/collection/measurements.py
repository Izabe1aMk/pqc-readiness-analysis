"""Collect published PQC observations, without probing websites."""

import argparse
import json
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import pandas as pd
import requests

TABLE = "c234186b-088b-4e1d-be91-9483faf7bc57"
VERSION = "bfbb69ce-c0fb-55ec-a86b-84107aaafcc4"
SOURCE = (
    "https://mostlyright.md/datasets/post-quantum-tls-readiness-of-top-1m-websites-2026"
)
URL = f"https://api.mostlyright.md/api/v2/public/tables/{TABLE}/query"
COLS = [
    "host",
    "status",
    "pqc_posture",
    "pqc_kex_supported",
    "tls_version",
    "negotiated_group",
    "edge_provider",
    "is_cdn_fronted",
    "tranco_rank",
    "effective_host",
    "cert_key_alg",
    "cert_key_bits",
    "cert_sig_alg",
    "cert_issuer_org",
    "cert_validity_days",
    "cert_verified",
    "www_fallback_used",
    "split_client_hello_bug",
    "probed_at",
    "openssl_version",
]
FIELDS = COLS + ["source_version_id", "source_url"]


def host(value):
    return str(value).strip().lower().rstrip(".")


def atomic_json(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    tmp.replace(path)


def atomic_csv(path, df):
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False)
    tmp.replace(path)


def retry_delay(response, attempt):
    delay = 5 * 2**attempt
    raw = response.headers.get("Retry-After") if response is not None else None
    if raw:
        try:
            delay = max(delay, float(raw))
        except ValueError:
            try:
                delay = max(
                    delay,
                    (
                        parsedate_to_datetime(raw) - datetime.now(timezone.utc)
                    ).total_seconds(),
                )
            except (ValueError, TypeError, OverflowError):
                raise RuntimeError("Unrecognized Retry-After; stopping safely.")
    if delay > 120:
        raise RuntimeError(
            f"Server requests cooldown of {delay:.0f}s; resume after cooldown."
        )
    return delay


def query(session, payload):
    for attempt in range(4):
        response = None
        try:
            response = session.post(URL, json=payload, timeout=60)
        except (requests.Timeout, requests.ConnectionError):
            pass
        if response is not None and response.status_code == 200:
            return response.json()
        if response is not None and response.status_code not in (
            429,
            500,
            502,
            503,
            504,
        ):
            raise RuntimeError(
                f"API HTTP {response.status_code}; check current catalog, permissions and query settings. Response: {response.text[:500]}"
            )
        if attempt == 3:
            raise RuntimeError("Temporary API failure persists; resume later.")
        delay = retry_delay(response, attempt)
        print(f"Temporary API failure; retry in {delay:.0f}s", flush=True)
        time.sleep(delay)
    raise AssertionError("unreachable")


def collect_batch(session, batch):
    payload = {
        "columns": COLS,
        "filters": [{"column": "host", "operator": "in", "value": batch}],
        "limit": 100,
    }
    rows = {}
    cursors = set()
    while True:
        data = query(session, payload)
        if data["table"]["id"] != TABLE or data["table"]["version_id"] != VERSION:
            raise RuntimeError(
                "Published table version changed; refusing to mix snapshots."
            )
        for row in data["rows"]:
            h = host(row["host"])
            if h not in batch or h in rows:
                raise RuntimeError("Unexpected or duplicate hostname in response.")
            if any(c not in row for c in COLS):
                raise RuntimeError("Missing requested response columns.")
            rows[h] = {
                **{c: row[c] for c in COLS},
                "host": h,
                "source_version_id": VERSION,
                "source_url": SOURCE,
            }
        cursor = data.get("next_cursor")
        if not cursor:
            if data.get("execution", {}).get("truncated"):
                raise RuntimeError("Truncated result without cursor; batch not saved.")
            break
        if cursor in cursors:
            raise RuntimeError("Repeated pagination cursor.")
        cursors.add(cursor)
        payload["cursor"] = cursor
        time.sleep(2)
    return rows


def boolean(v):
    if str(v).lower() == "true":
        return True
    if str(v).lower() == "false":
        return False
    return None


def label(row):
    if (
        row.get("status") != "ok"
        or boolean(row.get("split_client_hello_bug")) is not False
    ):
        return None
    flag = boolean(row.get("pqc_kex_supported"))
    posture = row.get("pqc_posture")
    group = str(row.get("negotiated_group") or "").strip()
    if (
        flag is True
        and posture in ("pqc_hybrid", "pqc_cnsa2")
        and group
        and "MLKEM" in group.upper()
    ):
        return 1
    if (
        flag is False
        and posture in ("classical_tls13", "legacy_tls")
        and group
        and "MLKEM" not in group.upper()
        and group.lower() not in ("nan", "none", "unknown")
    ):
        return 0
    return None


def export(df, cache, output):
    records = cache["records"]
    matched = [
        records[h] for h in df["_join_host"] if h in records and records[h] is not None
    ]
    m = pd.DataFrame(matched, columns=FIELDS)
    atomic_csv(output / "tls_measurements.csv", m)
    joined = df.merge(
        m.add_prefix("measurement_"),
        left_on="_join_host",
        right_on="measurement_host",
        how="left",
        validate="one_to_one",
    )
    joined["measurement_lookup_status"] = [
        "NOT_QUERIED"
        if h not in records
        else "NOT_IN_SOURCE"
        if records[h] is None
        else "MATCHED"
        for h in joined["_join_host"]
    ]
    joined["observed_pqc_negotiation"] = pd.array(
        [
            label(records[h]) if h in records and records[h] is not None else None
            for h in joined["_join_host"]
        ],
        dtype="Int64",
    )
    atomic_csv(output / "integrated_dataset.csv", joined.drop(columns="_join_host"))
    print("\nLookup results:")
    print(joined["measurement_lookup_status"].value_counts().to_string())
    print("\nObserved PQC negotiation (1=yes, 0=classical, <NA>=unknown):")
    print(joined["observed_pqc_negotiation"].value_counts(dropna=False).to_string())
    print(
        f"Conclusive labels: {joined.observed_pqc_negotiation.notna().sum()}/{len(joined)}"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True)
    p.add_argument(
        "--seed", default=None, help="Optional seed from this exact snapshot only"
    )
    p.add_argument("--output-dir", default=".")
    p.add_argument(
        "--limit", type=int, help="Maximum previously unqueried domains this run"
    )
    p.add_argument(
        "--offline",
        action="store_true",
        help="Export existing evidence only; no API calls",
    )
    a = p.parse_args()
    if a.limit is not None and a.limit < 1:
        p.error("--limit must be positive")
    output = Path(a.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "snapshot_cache.json"
    df = pd.read_csv(a.input)
    if df.official_domain_candidate.isna().any():
        raise ValueError("Missing candidate hostname.")
    df["_join_host"] = df.official_domain_candidate.map(host)
    if (
        df["_join_host"].duplicated().any()
        or not df["_join_host"].str.fullmatch(r"[a-z0-9.-]+\.[a-z0-9-]+").all()
    ):
        raise ValueError("Duplicate or invalid hostname; review input.")
    cache = (
        json.loads(path.read_text(encoding="utf-8"))
        if path.exists()
        else {"table": TABLE, "version": VERSION, "records": {}}
    )
    if cache["table"] != TABLE or cache["version"] != VERSION:
        raise ValueError("Incompatible cache snapshot.")
    if a.seed:
        seed = pd.read_csv(a.seed)
        if (
            not set(FIELDS).issubset(seed.columns)
            or not seed.source_version_id.eq(VERSION).all()
            or not seed.source_url.eq(SOURCE).all()
        ):
            raise ValueError("Seed measurements have wrong schema or provenance.")
        if seed.host.map(host).duplicated().any():
            raise ValueError("Duplicate seed hostnames.")
        for row in json.loads(seed[FIELDS].to_json(orient="records")):
            h = host(row["host"])
            row["host"] = h
            if h not in cache["records"] or cache["records"][h] is None:
                cache["records"][h] = row
    atomic_json(path, cache)
    remaining = [h for h in df["_join_host"] if h not in cache["records"]]
    print(
        f"Candidates: {len(df)}; cached: {len(df) - len(remaining)}; pending: {len(remaining)}"
    )
    export(df, cache, output)
    if a.offline or not remaining:
        return
    key = os.environ.get("MOSTLYRIGHT_API_KEY")
    if not key:
        raise RuntimeError("Set MOSTLYRIGHT_API_KEY in your terminal first.")
    remaining = remaining[: a.limit]
    with requests.Session() as session:
        session.headers.update({"x-api-key": key})
        try:
            for i in range(0, len(remaining), 20):
                batch = remaining[i : i + 20]
                rows = collect_batch(session, batch)
                cache["records"].update({h: rows.get(h) for h in batch})
                atomic_json(path, cache)
                print(
                    f"Batch complete: {min(i + 20, len(remaining))}/{len(remaining)} new domains; {len(rows)} matched.",
                    flush=True,
                )
                time.sleep(2)
        finally:
            export(df, cache, output)
            print("Completed batches preserved in snapshot-specific cache.")


if __name__ == "__main__":
    main()
