import pandas as pd
from collections import Counter


def run(out, base, quota, membership=None):
    old = pd.read_csv(base).fillna('')
    pool = pd.read_csv(out/'discovered.csv').fillna('')
    def norm(x): return str(x).strip().lower().removeprefix('www.').rstrip('.')
    seen = set(old.official_domain_candidate.map(norm))
    ids = set(old.get('wikidata_qid', pd.Series(dtype=str))) | set(old.get('v4_candidate_qid', pd.Series(dtype=str)))
    # Manual review from the 49-candidate test; exclude pending corrections.
    excluded = {'Q111182502': 'sector conflict', 'Q4205546': 'unrelated website', 'Q139569665': 'sector uncertain', 'Q688452': 'country uncertain'}
    pool['review_exclusion'] = pool.wikidata_qid.map(excluded).fillna('')
    pool[pool.review_exclusion != ''].to_csv(out/'excluded_candidates.csv', index=False)
    pool = pool[pool.review_exclusion == ''].drop(columns='review_exclusion')
    membership = membership or {}
    def coverage(r):
        return membership.get(str(r['official_domain_candidate']).strip().lower().rstrip('.'), 'NOT_QUERIED')
    selected, report = [], []
    # Prefer countries with fewer existing and newly selected candidates within a region.
    counts = Counter(zip(old.region, old.country))
    for sector in sorted(old.sector.unique()):
        for region in sorted(old.region.unique()):
            group = pool[(pool.sector == sector) & (pool.region == region)].sample(frac=1, random_state=42)
            rows = group.to_dict('records')
            n = 0
            matched = 0
            while rows and n < quota:
                rows.sort(key=lambda r: ({'MATCHED':0, 'NOT_QUERIED':1, 'NOT_IN_SOURCE':2}[coverage(r)], counts[(region, r['country'])]))
                r = rows.pop(0)
                h, qid = norm(r['official_domain_candidate']), r['wikidata_qid']
                if not h or not qid or h in seen or qid in ids: continue
                seen.add(h); ids.add(qid); n += 1
                counts[(region,r['country'])] += 1
                matched += coverage(r) == 'MATCHED'
                selected.append({'sample_id':'EXP-'+qid, **r, 'sampling_source_membership': coverage(r)})
            report.append({'sector':sector,'region':region,'target':quota,'selected':n,'shortage':quota-n,'pool_rows':len(group),'selected_source_matched':matched})
            print(sector, region, n, '/', quota, flush=True)
    pd.DataFrame(selected,columns=['sample_id',*pool.columns,'sampling_source_membership']).to_csv(out/'sampled.csv',index=False)
    pd.DataFrame(report).to_csv(out/'sampling_shortages.csv',index=False)
    print('Selected',len(selected),'of',quota*len(report),'; shortages are not filled with fabricated rows.',flush=True)
