"""Conservative metadata reassessment and optional Wikidata corroboration."""
import argparse, re, time, unicodedata, threading
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone
import pandas as pd
import requests

# Hypotheses from V1 metadata; NOT independently verified aliases.
ALIASES = {'JPMorgan Chase':['JPMorganChase'], 'BBVA Mexico':['BBVA México'], 'ING Group':['ING'], 'Karolinska University Hospital':['Karolinska Universitetssjukhuset'], 'Federal Government of Germany':['Bundesregierung'], 'Government of Estonia':['Eesti.ee'], 'Nigeria.gov.ng':['Nigerian Information Portal'], 'Bharti Airtel':['Airtel'], 'Claro Brasil':['Claro'], 'Sembcorp Industries':['Sembcorp'], 'Nigerian National Petroleum Company':['NNPC'], 'Sorbonne University':['Sorbonne Université'], 'Technical University of Munich':['TUM'], 'University of Amsterdam':['Universiteit van Amsterdam'], 'University of Chile':['Universidad de Chile'], 'University of Buenos Aires':['Universidad de Buenos Aires'], 'Grupo Nacional Provincial':['GNP Seguros'], 'Aerolineas Argentinas':['Aerolíneas Argentinas'], 'Sea Limited':['Sea'], 'BT Group':['BT']}
BLOCK = re.compile(r'access denied|request rejected|request has been blocked|just a moment|captcha|loading site please wait|verify you are human', re.I)
def norm(s):
    return ' '.join(re.findall(r'\w+', ''.join(c for c in unicodedata.normalize('NFKD',str(s).casefold()) if not unicodedata.combining(c))))
def host(s):
    return (urlsplit(s if '://' in s else 'https://'+s).hostname or '').lower().removeprefix('www.') if s else ''
def relation(a,b):
    if not a or not b: return 'UNKNOWN'
    if a==b: return 'SAME_HOST'
    if a.endswith('.'+b) or b.endswith('.'+a): return 'SUBDOMAIN_RELATION'
    return 'DIFFERENT_HOST'
def exact(a,b):
    return bool(a) and (' '+a+' ') in (' '+b+' ')
def score(a,b):
    if not a or not b: return 0
    return round(100*SequenceMatcher(None,a,b).ratio(),1)
def assess(r):
    name=norm(r['organization_name']); title=norm(r['page_title']); desc=norm(r['page_description']); evidence=title+' '+desc
    rel=relation(host(r['official_domain_candidate']),host(r['final_host']))
    aliases=[a for a in ALIASES.get(r['organization_name'],[]) if exact(norm(a),evidence)]
    # Compare title segments rather than the entire description.
    parts=[norm(p) for p in re.split(r'[|–—:]',r['page_title'])]; fuzzy=max([score(name,p) for p in parts]+[0])
    kind='NONE'; status='IDENTITY_REVIEW'
    if r['review_status']=='CONNECTION_REVIEW': status='CONNECTION_REVIEW'
    elif r['response_code'] not in ('200','200.0'): status='HTTP_REVIEW'
    elif r['review_status']=='NON_HTML_REVIEW': status='NON_HTML_REVIEW'
    elif BLOCK.search(r['page_title']+' '+r['page_description']): status='BLOCK_PAGE_REVIEW'
    elif not r['final_url'].startswith('https://') or rel in ('DIFFERENT_HOST','UNKNOWN'): status='REDIRECT_REVIEW'
    elif exact(name,evidence): kind='EXACT_NORMALIZED'; status='PROVISIONAL_MATCH'
    elif len(name.replace(' ',''))>=5 and name.replace(' ','') in title.replace(' ',''): kind='COMPACT_TITLE_MATCH'; status='PROVISIONAL_MATCH'
    elif aliases: kind='UNVERIFIED_ALIAS'; status='ALIAS_REVIEW'
    elif fuzzy>=85: kind='FUZZY_TITLE'; status='FUZZY_REVIEW'
    return dict(v2_status=status,v2_name_evidence=kind,v2_alias_candidates='; '.join(aliases),v2_title_similarity=fuzzy,v2_host_relation=rel)

def corroborate(r,session,gate):
    result=dict(independent_status='NO_MATCH',independent_source='',independent_label='',independent_website='',independent_checked_at=datetime.now(timezone.utc).isoformat(),independent_error='')
    endpoint='https://www.wikidata.org/w/api.php'
    try:
        def query(params):
            gate()
            resp=session.get(endpoint,params={**params,'format':'json'},timeout=20); resp.raise_for_status(); data=resp.json()
            if 'error' in data: raise ValueError(str(data['error']))
            return data
        data=query({'action':'wbsearchentities','search':r['organization_name'],'language':'en','limit':5})
        ids=[x['id'] for x in data.get('search',[]) if re.fullmatch(r'Q\d+',x['id'])]
        if not ids: return result
        entities=query({'action':'wbgetentities','ids':'|'.join(ids),'props':'labels|aliases|claims','languages':'en'}).get('entities',{})
        matches=[]
        for q,e in entities.items():
            label=e.get('labels',{}).get('en',{}).get('value','')
            names=[label]+[a['value'] for a in e.get('aliases',{}).get('en',[])]
            if norm(r['organization_name']) not in [norm(n) for n in names]: continue
            for claim in e.get('claims',{}).get('P856',[]):
                if claim.get('rank')=='deprecated': continue
                url=claim.get('mainsnak',{}).get('datavalue',{}).get('value','')
                if isinstance(url,str) and host(url)==host(r['official_domain_candidate']): matches.append((q,label,url)); break
        if len(matches)==1:
            q,label,url=matches[0]; result.update(independent_status='WIKIDATA_NAME_DOMAIN_MATCH',independent_source='https://www.wikidata.org/wiki/'+q,independent_label=label,independent_website=url)
        elif len(matches)>1: result['independent_status']='AMBIGUOUS_MATCH'
    except (requests.RequestException,ValueError,KeyError) as e: result.update(independent_status='SOURCE_ERROR',independent_error=str(e)[:300])
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='validation_results.csv');p.add_argument('--output',default='validation_v2.csv');p.add_argument('--independent',action='store_true');p.add_argument('--limit',type=int);p.add_argument('--retry-errors',action='store_true');p.add_argument('--workers',type=int,choices=range(1,4),default=3);a=p.parse_args()
    out=Path(a.output)
    if out.resolve()==Path(a.input).resolve(): raise ValueError('Choose a separate output file')
    df=pd.read_csv(a.input,dtype=str,keep_default_na=False)
    if df.sample_id.duplicated().any(): raise ValueError('Duplicate IDs')
    old=pd.read_csv(out,dtype=str,keep_default_na=False) if out.exists() else pd.DataFrame()
    prior={r['sample_id']:r for r in old.to_dict('records')}; rows=[]
    keys=['independent_status','independent_source','independent_label','independent_website','independent_checked_at','independent_error']
    for r in df.to_dict('records'):
        prev=prior.get(r['sample_id'],{}); keep=all(prev.get(k)==r.get(k) for k in ['organization_name','official_domain_candidate'])
        rows.append({**r,**assess(r),**{k:prev.get(k,'') if keep else '' for k in keys}})
    def save():
        tmp=out.with_suffix('.tmp.csv');pd.DataFrame(rows).to_csv(tmp,index=False,encoding='utf-8-sig');tmp.replace(out)
    save()
    if a.independent:
        lock=threading.Lock()
        next_request=0.0
        stopped=threading.Event()
        def gate():
            nonlocal next_request
            with lock:
                if stopped.is_set(): raise ValueError('Stopped after source error')
                time.sleep(max(0,next_request-time.monotonic()))
                if stopped.is_set(): raise ValueError('Stopped after source error')
                next_request=time.monotonic()+2
        def work(r):
            with requests.Session() as session:
                session.headers['User-Agent']='AcademicPQCResearch/2.1 (public organization metadata research)'
                result=corroborate(r,session,gate)
                if result['independent_status']=='SOURCE_ERROR': stopped.set()
                return result
        pending=[r for r in rows if not r['independent_status'] or (a.retry_errors and r['independent_status']=='SOURCE_ERROR')]
        if a.limit is not None: pending=pending[:max(0,a.limit)]
        queue=iter(pending); done_count=0
        started=time.monotonic()
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            active={}
            def submit():
                if not stopped.is_set():
                    r=next(queue,None)
                    if r is not None: active[pool.submit(work,r)]=r
            for _ in range(a.workers): submit()
            while active:
                completed,_=wait(active,return_when=FIRST_COMPLETED)
                for future in completed:
                    r=active.pop(future); result=future.result()
                    if result['independent_error']!='Stopped after source error':
                        r.update(result);save();done_count+=1
                        print(f"[{done_count}/{len(pending)}] {r['sample_id']} {r['independent_status']} elapsed={time.monotonic()-started:.1f}s",flush=True)
                for _ in completed: submit()
        if stopped.is_set(): print('Source error: stopped submitting requests; rerun with --retry-errors after resolving the issue.')
    print(pd.DataFrame(rows).v2_status.value_counts().to_string())
    print('Saved',out)
if __name__=='__main__': main()
