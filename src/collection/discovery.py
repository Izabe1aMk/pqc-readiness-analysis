import json
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import requests

CLASSES = {
    "Banking and finance": ["Q22687"],
    "Healthcare": ["Q16917"],
    "Government": ["Q327333"],
    "Technology": ["Q1058914"],
    "Telecommunications": ["Q2401749"],
    "Energy": ["Q1341478", "Q1326624", "Q14941854"],
    "Education": ["Q3918"],
    "Insurance": ["Q2143354", "Q563787"],
    "Retail and e-commerce": ["Q507619", "Q213441"],
    "Transport and logistics": ["Q46970", "Q1468664"],
}
# Preserve the original project's regional classification, including Mexico.
COUNTRIES = {
    "North America": [
        ("Q30", "US", "United States"),
        ("Q16", "CA", "Canada"),
        ("Q96", "MX", "Mexico"),
    ],
    "Europe": [
        ("Q142", "FR", "France"),
        ("Q145", "GB", "United Kingdom"),
        ("Q183", "DE", "Germany"),
        ("Q55", "NL", "Netherlands"),
        ("Q34", "SE", "Sweden"),
        ("Q29", "ES", "Spain"),
        ("Q39", "CH", "Switzerland"),
        ("Q33", "FI", "Finland"),
        ("Q20", "NO", "Norway"),
        ("Q35", "DK", "Denmark"),
        ("Q191", "EE", "Estonia"),
    ],
    "Asia": [
        ("Q17", "JP", "Japan"),
        ("Q668", "IN", "India"),
        ("Q334", "SG", "Singapore"),
        ("Q884", "KR", "South Korea"),
    ],
    "Latin America": [
        ("Q155", "BR", "Brazil"),
        ("Q298", "CL", "Chile"),
        ("Q414", "AR", "Argentina"),
        ("Q739", "CO", "Colombia"),
    ],
    "Africa and Middle East": [
        ("Q258", "ZA", "South Africa"),
        ("Q1033", "NG", "Nigeria"),
        ("Q114", "KE", "Kenya"),
        ("Q878", "AE", "United Arab Emirates"),
        ("Q115", "ET", "Ethiopia"),
    ],
}
COLS = [
    "organization_name",
    "official_domain_candidate",
    "official_website_source",
    "country",
    "region",
    "sector",
    "wikidata_qid",
    "discovery_directory_url",
    "discovery_class",
    "country_iso",
]


def request(session, query):
    for attempt in range(3):
        try:
            r = session.get(
                "https://query.wikidata.org/sparql",
                params={"query": query, "format": "json"},
                timeout=(15, 75),
            )
            r.raise_for_status()
            return r.json()["results"]["bindings"]
        except (requests.RequestException, ValueError, KeyError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            print(
                f"  Attempt {attempt + 1}/3 failed: {status or type(exc).__name__}",
                flush=True,
            )
            if status and status not in (429, 500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            retry = getattr(getattr(exc, "response", None), "headers", {}).get(
                "Retry-After", ""
            )
            time.sleep(max(5 * 2**attempt, int(retry) if retry.isdigit() else 0))


def make_query(kind, country, limit, offset):
    return f"""SELECT ?org ?website ?orgLabel WHERE {{
      {{ SELECT DISTINCT ?org ?website WHERE {{
        ?org wdt:P31 wd:{kind}; wdt:P17 wd:{country}; wdt:P856 ?website.
      }} ORDER BY ?org ?website LIMIT {limit} OFFSET {offset} }}
      OPTIONAL {{ ?org rdfs:label ?orgLabel. FILTER(LANG(?orgLabel) = "en") }}
    }}"""


def discover(out, quota, contact, base):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "discovery_checkpoints_v2"
    cache.mkdir(exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = f"UFAR-PQC-research/2.0 ({contact})"

    old = set()
    norm = lambda h: str(h).lower().removeprefix("www.").rstrip(".")
    if base.exists():
        old = set(pd.read_csv(base).official_domain_candidate.map(norm))
    all_rows = []
    failures = []
    limit = 100
    target = max(5, quota * 3)
    for sector_index, (sector, kinds) in enumerate(CLASSES.items()):
        for region, countries in COUNTRIES.items():
            rows = []
            seen = set()
            ids = set()
            # Rotate country order by sector; avoid filling a regional pool from one country.
            shift = sector_index % len(countries)
            countries = countries[shift:] + countries[:shift]
            per_country_cap = max(5, quota * 2)
            country_counts = {}

            def enough(rows=rows, country_counts=country_counts, countries=countries):
                return len(rows) >= target and len(country_counts) >= min(
                    2, len(countries)
                )

            print(f"[{sector} / {region}] target pool {target}", flush=True)
            for offset in (0, 100, 200):
                for cq, iso, country in countries:
                    for kind in kinds:
                        if (
                            enough()
                            or country_counts.get(country, 0) >= per_country_cap
                        ):
                            break
                        path = cache / f"{kind}_{cq}_{limit}_{offset}.json"
                        print(f"  {country}, {kind}, offset {offset}", flush=True)
                        try:
                            if path.exists():
                                bindings = json.loads(path.read_text(encoding="utf-8"))
                            else:
                                bindings = request(
                                    session, make_query(kind, cq, limit, offset)
                                )
                                tmp = path.with_suffix(".tmp")
                                tmp.write_text(json.dumps(bindings), encoding="utf-8")
                                tmp.replace(path)
                                time.sleep(2)
                        except (requests.RequestException, ValueError, KeyError) as exc:
                            failures.append(
                                {
                                    "sector": sector,
                                    "region": region,
                                    "country": country,
                                    "kind": kind,
                                    "offset": offset,
                                    "error": str(exc)[:250],
                                }
                            )
                            continue
                        for b in bindings:
                            if country_counts.get(country, 0) >= per_country_cap:
                                break

                            def v(k, binding=b):
                                return binding.get(k, {}).get("value", "")

                            try:
                                u = urlsplit(v("website"))
                                h = norm(u.hostname or "")
                            except ValueError:
                                continue
                            qid = v("org").split("/")[-1]
                            if (
                                u.scheme not in ("http", "https")
                                or not h
                                or not v("orgLabel")
                                or h in old
                                or h in seen
                                or qid in ids
                            ):
                                continue
                            seen.add(h)
                            ids.add(qid)
                            country_counts[country] = country_counts.get(country, 0) + 1
                            rows.append(
                                {
                                    "organization_name": v("orgLabel"),
                                    "official_domain_candidate": h,
                                    "official_website_source": v("website"),
                                    "country": country,
                                    "region": region,
                                    "sector": sector,
                                    "wikidata_qid": qid,
                                    "discovery_directory_url": v("org"),
                                    "discovery_class": "http://www.wikidata.org/entity/"
                                    + kind,
                                    "country_iso": iso,
                                }
                            )
                    if enough():
                        break
                if enough():
                    break
            all_rows.extend(rows)
            print(f"  Pool: {len(rows)}; desired sample: {quota}", flush=True)
            pd.DataFrame(all_rows, columns=COLS).to_csv(
                out / "discovered_organizations.csv", index=False
            )
            pd.DataFrame(
                failures,
                columns=["sector", "region", "country", "kind", "offset", "error"],
            ).to_csv(out / "discovery_errors.csv", index=False)
    if not all_rows:
        raise RuntimeError(
            "No candidates discovered; inspect discovery_errors.csv and rerun."
        )
    print(
        f"Discovery complete: {len(all_rows)} pool rows, {len(failures)} failed queries.",
        flush=True,
    )


def sample(out, base, quota, membership=None):
    old = pd.read_csv(base).fillna("")
    pool = pd.read_csv(out / "discovered_organizations.csv").fillna("")

    def norm(x):
        return str(x).strip().lower().removeprefix("www.").rstrip(".")

    seen = set(old.official_domain_candidate.map(norm))
    ids = set(old.get("wikidata_qid", pd.Series(dtype=str))) | set(
        old.get("v4_candidate_qid", pd.Series(dtype=str))
    )
    # Manual review from the 49-candidate test; exclude pending corrections.
    excluded = {
        "Q111182502": "sector conflict",
        "Q4205546": "unrelated website",
        "Q139569665": "sector uncertain",
        "Q688452": "country uncertain",
    }
    pool["review_exclusion"] = pool.wikidata_qid.map(excluded).fillna("")
    pool[pool.review_exclusion != ""].to_csv(
        out / "excluded_candidates.csv", index=False
    )
    pool = pool[pool.review_exclusion == ""].drop(columns="review_exclusion")
    membership = membership or {}

    def coverage(r):
        return membership.get(
            str(r["official_domain_candidate"]).strip().lower().rstrip("."),
            "NOT_QUERIED",
        )

    selected, report = [], []
    # Prefer countries with fewer existing and newly selected candidates within a region.
    counts = Counter(zip(old.region, old.country))
    for sector in sorted(old.sector.unique()):
        for region in sorted(old.region.unique()):
            group = pool[(pool.sector == sector) & (pool.region == region)].sample(
                frac=1, random_state=42
            )
            rows = group.to_dict("records")
            n = 0
            matched = 0
            while rows and n < quota:
                rows.sort(
                    key=lambda r: (
                        {"MATCHED": 0, "NOT_QUERIED": 1, "NOT_IN_SOURCE": 2}[
                            coverage(r)
                        ],
                        counts[(region, r["country"])],
                    )
                )
                r = rows.pop(0)
                h, qid = norm(r["official_domain_candidate"]), r["wikidata_qid"]
                if not h or not qid or h in seen or qid in ids:
                    continue
                seen.add(h)
                ids.add(qid)
                n += 1
                counts[(region, r["country"])] += 1
                matched += coverage(r) == "MATCHED"
                selected.append(
                    {
                        "sample_id": "EXP-" + qid,
                        **r,
                        "sampling_source_membership": coverage(r),
                    }
                )
            report.append(
                {
                    "sector": sector,
                    "region": region,
                    "target": quota,
                    "selected": n,
                    "shortage": quota - n,
                    "pool_rows": len(group),
                    "selected_source_matched": matched,
                }
            )
            print(sector, region, n, "/", quota, flush=True)
    pd.DataFrame(
        selected, columns=["sample_id", *pool.columns, "sampling_source_membership"]
    ).to_csv(out / "sampled_organizations.csv", index=False)
    pd.DataFrame(report).to_csv(out / "sampling_shortages.csv", index=False)
    print(
        "Selected",
        len(selected),
        "of",
        quota * len(report),
        "; shortages are not filled with fabricated rows.",
        flush=True,
    )
