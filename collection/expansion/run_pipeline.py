"""Run expansion with optional bounded source-membership screening."""
import argparse
import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
import pandas as pd

COLLECTOR = Path(__file__).resolve().parent / 'collect_pqc_api_v2.py'
CACHE = 'pqc_api_cache_200.json'
MODES = ('test', 'medium', 'full')

def merge_caches(root, out):
    original = json.loads((root / 'collection' / 'pilot' / CACHE).read_text(encoding='utf-8'))
    merged = {'table': original['table'], 'version': original['version'], 'records': dict(original['records'])}
    sources = [root/'data'/m/CACHE for m in MODES]
    sources += [root/'data'/m/'coverage_preflight'/CACHE for m in MODES]
    for path in sources:
        if not path.exists(): continue
        other = json.loads(path.read_text(encoding='utf-8'))
        if any(other[k] != merged[k] for k in ('table','version')):
            raise RuntimeError(f'Incompatible cache snapshot: {path}')
        for h, value in other['records'].items():
            if h in merged['records'] and merged['records'][h] != value:
                raise RuntimeError(f'Conflicting cached observation for {h}: {path}; review before proceeding')
            merged['records'][h] = value
    out.mkdir(parents=True, exist_ok=True)
    dest = out/CACHE
    tmp = dest.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(merged, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    tmp.replace(dest)
    print(f'Combined cached domains: {len(merged["records"])}', flush=True)
    return merged

def reuse_discovery(root, out):
    dest = out/'discovery_checkpoints_v2'; dest.mkdir(exist_ok=True)
    for mode in MODES:
        src = root/'data'/mode/'discovery_checkpoints_v2'
        if src == dest: continue
        for file in src.glob('*.json'):
            if not (dest/file.name).exists(): shutil.copy2(file, dest/file.name)

def collector(root, input_file, output, *flags):
    subprocess.run([sys.executable, str(COLLECTOR), '--input', str(input_file), '--seed', str(root/'collection'/'pilot'/'pqc_measurements_200.csv'), '--output-dir', str(output), *flags], check=True)

def screening_input(out, base, budget, cache):
    """Round robin across strata; never inspect measurement outcomes."""
    pool = pd.read_csv(out/'discovered.csv').fillna('')
    old = pd.read_csv(base)
    norm = lambda x: str(x).strip().lower().rstrip('.')
    old_hosts = set(old.official_domain_candidate.map(norm))
    pool['official_domain_candidate'] = pool.official_domain_candidate.map(norm)
    pool = pool[~pool.official_domain_candidate.isin(old_hosts)]
    pool = pool[pool.official_domain_candidate.str.fullmatch(r'[a-z0-9.-]+\.[a-z0-9-]+')]
    pool = pool[~pool.wikidata_qid.isin({'Q111182502','Q4205546','Q139569665','Q688452'})]
    pool = pool[~pool.official_domain_candidate.isin(cache['records'])]
    pool = pool.sample(frac=1, random_state=42).drop_duplicates('official_domain_candidate')
    pool['_round'] = pool.groupby(['sector','region']).cumcount()
    pool = pool.sort_values(['_round','sector','region']).head(budget).drop(columns='_round')
    path = out/'coverage_screening_input.csv'
    pool.to_csv(path, index=False)
    return path, len(pool)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=MODES, default='test')
    p.add_argument('--contact', required=True)
    p.add_argument('--measure', action='store_true')
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument('--coverage-first', action='store_true', help='Prefer domains present in the published measurement source; changes sampling frame')
    p.add_argument('--max-new-lookups', type=int, default=600, help='Cap newly screened domains in this run; no extra final lookup in coverage-first mode')
    a = p.parse_args()
    if a.coverage_first and not a.measure: p.error('--coverage-first requires --measure (uses API allowance)')
    if a.max_new_lookups < 1: p.error('--max-new-lookups must be positive')
    root = a.root.resolve(); out = root/'data'/a.mode; out.mkdir(parents=True, exist_ok=True)
    base = root/'collection'/'pilot'/'validation_v5_reviewed.csv'; quota = {'test':1,'medium':5,'full':46}[a.mode]
    for file in (base,root/'collection'/'pilot'/CACHE,root/'collection'/'pilot'/'pqc_measurements_200.csv'):
        if not file.exists(): p.error('Missing '+str(file))
    reuse_discovery(root,out)
    importlib.import_module('01_discover_candidates').run(out,quota,a.contact)
    membership = None
    if a.coverage_first:
        pre = out/'coverage_preflight'
        cache = merge_caches(root,pre)
        path,n = screening_input(out,base,a.max_new_lookups,cache)
        print(f'Coverage screening: {n} new domains (membership only used for selection)', flush=True)
        if n: collector(root,path,pre,'--limit',str(n))
        cache = merge_caches(root,out)
        membership = {h:'NOT_IN_SOURCE' if row is None else 'MATCHED' for h,row in cache['records'].items()}
    importlib.import_module('02_sample_candidates').run(out,base,quota,membership)
    importlib.import_module('03_validate_websites').run(out,a.contact)
    importlib.import_module('04_validate_metadata').run(out,base)
    if not a.measure:
        print('Review metadata_review.csv and sampling shortages before rerunning with --measure'); return
    merge_caches(root,out)
    # In coverage-first mode the preflight is the only live lookup. Unknowns remain unknown.
    collector(root,out/'expanded_candidates.csv',out,*(['--offline'] if a.coverage_first else []))
    importlib.import_module('05_prepare_dataset').run(out)

if __name__ == '__main__': main()
