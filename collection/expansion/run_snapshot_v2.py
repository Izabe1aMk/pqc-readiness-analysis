"""Resume full PQC collection using the December 7 snapshot, isolated from older measurements."""
import argparse
import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
import pandas as pd
import collect_pqc_snapshot_v2 as pqc

CACHE = 'pqc_api_cache_200.json'
EXCLUDED = {'Q111182502','Q4205546','Q139569665','Q688452'}
# These columns describe the older probe or earlier manual measurement review.
# Preserve the original CSV in place; do not expose these fields as current measurements.
OLD_MEASUREMENT = {'tls_version','negotiated_key_exchange_group','pqc_status','cdn_or_edge_provider','measurement_date','pqc_measurement_check','source_method_note'}

def prepare_screening(out, base):
    old = pd.read_csv(base)
    pool = pd.read_csv(out/'discovered.csv').fillna('')
    pool['official_domain_candidate'] = pool.official_domain_candidate.map(pqc.host)
    pool = pool[~pool.wikidata_qid.isin(EXCLUDED)]
    pool = pool[pool.official_domain_candidate.str.fullmatch(r'[a-z0-9.-]+\.[a-z0-9-]+')]
    old_hosts = old.official_domain_candidate.map(pqc.host)
    if old_hosts.duplicated().any() or not old_hosts.str.fullmatch(r'[a-z0-9.-]+\.[a-z0-9-]+').all():
        raise ValueError('Original candidate hosts invalid or duplicated')
    pool = pool[~pool.official_domain_candidate.isin(old_hosts)]
    pool = pool.sample(frac=1, random_state=42).drop_duplicates('official_domain_candidate')
    pool['_round'] = pool.groupby(['sector','region']).cumcount()
    pool = pool.sort_values(['_round','sector','region'], kind='stable')
    hosts = pd.concat([old_hosts, pool.official_domain_candidate],ignore_index=True)
    return pd.DataFrame({'official_domain_candidate': hosts})

def read_cache(pre):
    p = pre/CACHE
    if not p.exists(): return {'table':pqc.TABLE,'version':pqc.VERSION,'records':{}}
    cache = json.loads(p.read_text(encoding='utf-8'))
    if cache['table'] != pqc.TABLE or cache['version'] != pqc.VERSION:
        raise ValueError('Wrong snapshot in new cache; refusing to mix evidence')
    for h,row in cache['records'].items():
        if row is not None and (row.get('source_version_id') != pqc.VERSION or row.get('host') != h or not set(pqc.FIELDS).issubset(row)):
            raise ValueError('Invalid cached observation: '+h)
    return cache

def reuse_html(root,out):
    dest=out/'website_cache_v3.json'
    cache=json.loads(dest.read_text(encoding='utf-8')) if dest.exists() else {}
    for mode in ('test','medium','full'):
        path=root/'data'/mode/dest.name
        if path.exists():
            for key,row in json.loads(path.read_text(encoding='utf-8')).items():
                # Only reuse successful HTML evidence, not old network failures.
                if isinstance(row,dict) and row.get('response_code')==200 and row.get('html') is True:
                    cache.setdefault(key,row)
    pqc.atomic_json(dest,cache)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--contact',required=True)
    p.add_argument('--smoke',action='store_true',help='Query up to five original domains; no scraping or final sampling')
    p.add_argument('--max-new-lookups',type=int,default=6000)
    a=p.parse_args()
    if a.max_new_lookups<1:p.error('Positive lookup budget required')
    root=a.root.resolve(); base=root/'collection'/'pilot'/'validation_v5_reviewed.csv'; source=root/'data'/'full'/'discovered.csv'
    for path in (base,source):
        if not path.is_file():p.error('Missing '+str(path))
    out=root/'data'/'full_snapshot_v2'; out.mkdir(parents=True,exist_ok=True)
    copied=out/'discovered.csv'
    if not copied.exists():shutil.copy2(source,copied)
    elif copied.read_bytes()!=source.read_bytes():print('Using the frozen discovery pool in full_snapshot_v2; original full pool has changed.',flush=True)
    pre=out/'coverage_preflight'; pre.mkdir(exist_ok=True)
    screen=prepare_screening(out,base)
    if a.smoke:screen=screen.head(5)
    path=out/('smoke_input.csv' if a.smoke else 'coverage_screening_input.csv')
    pqc.atomic_csv(path,screen)
    cache=read_cache(pre)
    pending=sum(h not in cache['records'] for h in screen.official_domain_candidate)
    print(f'Snapshot {pqc.VERSION}: {len(screen)} domains; {pending} pending.',flush=True)
    if pending:
        subprocess.run([sys.executable,str(Path(pqc.__file__).resolve()),'--input',str(path),'--output-dir',str(pre),'--limit',str(min(5 if a.smoke else a.max_new_lookups,pending))],check=True)
    cache=read_cache(pre)
    if a.smoke:
        for h in screen.official_domain_candidate:
            r=cache['records'].get(h)
            print(h, 'MATCHED' if r is not None else 'NOT_IN_SOURCE' if h in cache['records'] else 'NOT_QUERIED',r.get('effective_host') if r else '',pqc.label(r) if r else None)
        if not any(cache['records'].get(h) is not None for h in screen.official_domain_candidate):
            raise RuntimeError('No matched smoke-test rows; inspect before running full.')
        print('Smoke test complete. No website scraping or final dataset preparation performed.',flush=True);return
    pending=sum(h not in cache['records'] for h in screen.official_domain_candidate)
    if pending:
        print(f'{pending} domains still pending; rerun to finish screening before sampling.',flush=True);return
    membership={h:'NOT_IN_SOURCE' if r is None else 'MATCHED' for h,r in cache['records'].items()}
    importlib.import_module('02_sample_candidates').run(out,base,46,membership)
    reuse_html(root,out)
    importlib.import_module('03_validate_websites').run(out,a.contact)
    importlib.import_module('04_validate_metadata').run(out,base)
    df=pd.read_csv(out/'expanded_candidates.csv').drop(columns=list(OLD_MEASUREMENT),errors='ignore')
    df['_join_host']=df.official_domain_candidate.map(pqc.host)
    if df['_join_host'].duplicated().any():raise ValueError('Duplicate sampled domain')
    if not df['_join_host'].isin(cache['records']).all():raise ValueError('Unscreened sampled domain')
    pqc.export(df,cache,out)
    importlib.import_module('05_prepare_dataset').run(out)
    print('Final preliminary outputs:',out,flush=True)

if __name__=='__main__':main()
