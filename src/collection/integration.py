"""Resume full PQC collection using the December 7 snapshot, isolated from older measurements."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from src.collection import discovery, validation
from src.collection import measurements as pqc

CACHE = "snapshot_cache.json"
EXCLUDED = {"Q111182502", "Q4205546", "Q139569665", "Q688452"}
# These columns describe the older probe or earlier manual measurement review.
# Preserve the original CSV in place; do not expose these fields as current measurements.
OLD_MEASUREMENT = {
    "tls_version",
    "negotiated_key_exchange_group",
    "pqc_status",
    "cdn_or_edge_provider",
    "measurement_date",
    "pqc_measurement_check",
    "source_method_note",
}


def prepare_screening(out, base):
    old = pd.read_csv(base)
    pool = pd.read_csv(out / "discovered_organizations.csv").fillna("")
    pool["official_domain_candidate"] = pool.official_domain_candidate.map(pqc.host)
    pool = pool[~pool.wikidata_qid.isin(EXCLUDED)]
    pool = pool[
        pool.official_domain_candidate.str.fullmatch(r"[a-z0-9.-]+\.[a-z0-9-]+")
    ]
    old_hosts = old.official_domain_candidate.map(pqc.host)
    if (
        old_hosts.duplicated().any()
        or not old_hosts.str.fullmatch(r"[a-z0-9.-]+\.[a-z0-9-]+").all()
    ):
        raise ValueError("Original candidate hosts invalid or duplicated")
    pool = pool[~pool.official_domain_candidate.isin(old_hosts)]
    pool = pool.sample(frac=1, random_state=42).drop_duplicates(
        "official_domain_candidate"
    )
    pool["_round"] = pool.groupby(["sector", "region"]).cumcount()
    pool = pool.sort_values(["_round", "sector", "region"], kind="stable")
    hosts = pd.concat([old_hosts, pool.official_domain_candidate], ignore_index=True)
    return pd.DataFrame({"official_domain_candidate": hosts})


def read_cache(pre):
    p = pre / CACHE
    if not p.exists():
        return {"table": pqc.TABLE, "version": pqc.VERSION, "records": {}}
    cache = json.loads(p.read_text(encoding="utf-8"))
    if cache["table"] != pqc.TABLE or cache["version"] != pqc.VERSION:
        raise ValueError("Wrong snapshot in new cache; refusing to mix evidence")
    for h, row in cache["records"].items():
        if row is not None and (
            row.get("source_version_id") != pqc.VERSION
            or row.get("host") != h
            or not set(pqc.FIELDS).issubset(row)
        ):
            raise ValueError("Invalid cached observation: " + h)
    return cache


def collect(a):
    """Resume collection in an isolated directory. Never modify the frozen study."""
    base = a.root / "data/sources/reviewed_baseline.csv"
    out = a.out / "collection"
    out.mkdir(parents=True, exist_ok=True)
    source = a.root / "data/sources/discovered_organizations.csv"
    if a.discover:
        discovery.discover(out, 46, a.contact, base)
    elif not (out / source.name).exists():
        shutil.copyfile(source, out / source.name)
    pre = out / "coverage_preflight"
    pre.mkdir(exist_ok=True)
    screen = prepare_screening(out, base)
    if a.smoke:
        screen = screen.head(5)
    path = out / ("smoke_input.csv" if a.smoke else "screened_domains.csv")
    pqc.atomic_csv(path, screen)
    cache = read_cache(pre)
    pending = sum(h not in cache["records"] for h in screen.official_domain_candidate)
    print(
        f"Snapshot {pqc.VERSION}: {len(screen)} domains; {pending} pending.", flush=True
    )
    if pending:
        subprocess.run(
            [
                sys.executable,
                str(Path(pqc.__file__).resolve()),
                "--input",
                str(path),
                "--output-dir",
                str(pre),
                "--limit",
                str(min(5 if a.smoke else a.max_new_lookups, pending)),
            ],
            check=True,
        )
    cache = read_cache(pre)
    if a.smoke:
        for h in screen.official_domain_candidate:
            r = cache["records"].get(h)
            print(
                h,
                "MATCHED"
                if r is not None
                else "NOT_IN_SOURCE"
                if h in cache["records"]
                else "NOT_QUERIED",
                r.get("effective_host") if r else "",
                pqc.label(r) if r else None,
            )
        if not any(
            cache["records"].get(h) is not None
            for h in screen.official_domain_candidate
        ):
            raise RuntimeError(
                "No matched smoke-test rows; inspect before running full."
            )
        print(
            "Smoke test complete. No website scraping or final dataset preparation performed.",
            flush=True,
        )
        return
    pending = sum(h not in cache["records"] for h in screen.official_domain_candidate)
    if pending:
        print(
            f"{pending} domains still pending; rerun to finish screening before sampling.",
            flush=True,
        )
        return
    membership = {
        h: "NOT_IN_SOURCE" if r is None else "MATCHED"
        for h, r in cache["records"].items()
    }
    discovery.sample(out, base, 46, membership)

    validation.scrape(out, a.contact)
    validation.validate(out, base)
    df = pd.read_csv(out / "expanded_candidates.csv").drop(
        columns=list(OLD_MEASUREMENT), errors="ignore"
    )
    df["_join_host"] = df.official_domain_candidate.map(pqc.host)
    if df["_join_host"].duplicated().any():
        raise ValueError("Duplicate sampled domain")
    if not df["_join_host"].isin(cache["records"]).all():
        raise ValueError("Unscreened sampled domain")
    pqc.export(df, cache, out)

    print("Integrated dataset:", out / "integrated_dataset.csv")
