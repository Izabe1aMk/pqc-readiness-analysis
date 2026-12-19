"""Conservative metadata reassessment and optional Wikidata corroboration."""
import argparse, re, time, unicodedata, json, os
from email.utils import parsedate_to_datetime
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

class API:
    def __init__(self, cache, contact):
        self.path=Path(cache)
        self.cache=json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else {}
        self.session=requests.Session()
        self.session.headers['User-Agent']=f'AcademicPQCResearch/3.0 ({contact})'
        self.delay=5.0
        self.next=0.0
    def store(self,key,value):
        self.cache[key]=value
        tmp=self.path.with_suffix('.tmp'); tmp.write_text(json.dumps(self.cache,ensure_ascii=False),encoding='utf-8'); tmp.replace(self.path)
    def query(self,params):
        for attempt in range(4):
            time.sleep(max(0,self.next-time.monotonic()))
            response=None
            try:
                response=self.session.get('https://www.wikidata.org/w/api.php',params={**params,'format':'json','maxlag':5},timeout=30)
                if response.status_code not in (429,500,502,503,504):
                    response.raise_for_status(); data=response.json()
                    if 'error' not in data:
                        self.next=time.monotonic()+self.delay
                        return data
                    if data['error'].get('code') not in ('maxlag','ratelimited'): raise ValueError(str(data['error']))
            except (requests.Timeout,requests.ConnectionError): pass
            wait=max(60, 60*2**attempt)
            if response is not None and response.headers.get('Retry-After'):
                h=response.headers['Retry-After']
                try: wait=max(wait,float(h))
                except ValueError:
                    try: wait=max(wait,(parsedate_to_datetime(h)-datetime.now(timezone.utc)).total_seconds())
                    except (ValueError,TypeError): pass
            self.delay=min(60,self.delay*2)
            self.next=time.monotonic()+wait
            if attempt==3: raise RuntimeError(f'Source unavailable after four attempts; stop and respect cooldown of at least {wait:.0f}s')
            print(f'Source busy or rate limited; cooldown {wait:.0f}s',flush=True)
        raise RuntimeError('Source unavailable')
    def search(self,name):
        key='search:'+name
        if key not in self.cache:
            data=self.query({'action':'wbsearchentities','search':name,'language':'en','limit':5})
            self.store(key,[x['id'] for x in data['search'] if re.fullmatch(r'Q\d+',x['id'])])
        return self.cache[key]
    def entities(self,ids):
        missing=[q for q in sorted(set(ids)) if 'entity:'+q not in self.cache]
        for i in range(0,len(missing),50):
            batch=missing[i:i+50]
            data=self.query({'action':'wbgetentities','ids':'|'.join(batch),'props':'labels|aliases|claims','languages':'en'})['entities']
            for q in batch:
                if q not in data: raise ValueError('Missing entity response: '+q)
                self.cache['entity:'+q]=data[q]
            self.store('last_entity_batch',datetime.now(timezone.utc).isoformat())
        return {q:self.cache['entity:'+q] for q in ids}

def match(r,entities):
    result=dict(independent_status='NO_MATCH',independent_source='',independent_label='',independent_website='',independent_checked_at=datetime.now(timezone.utc).isoformat(),independent_error='')
    matches=[]
    for q,e in entities.items():
        label=e.get('labels',{}).get('en',{}).get('value','')
        names=[label]+[a['value'] for a in e.get('aliases',{}).get('en',[])]
        if norm(r['organization_name']) not in [norm(n) for n in names]: continue
        for claim in e.get('claims',{}).get('P856',[]):
            if claim.get('rank')=='deprecated': continue
            url=claim.get('mainsnak',{}).get('datavalue',{}).get('value','')
            if isinstance(url,str) and host(url)==host(r['official_domain_candidate']):
                matches.append((q,label,url));break
    if len(matches)==1:
        q,label,url=matches[0];result.update(independent_status='WIKIDATA_NAME_DOMAIN_MATCH',independent_source='https://www.wikidata.org/wiki/'+q,independent_label=label,independent_website=url)
    elif len(matches)>1: result['independent_status']='AMBIGUOUS_MATCH'
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='validation_results.csv');p.add_argument('--output',default='validation_v2.csv');p.add_argument('--cache',default='wikidata_cache.json');p.add_argument('--contact',default=os.environ.get('PQC_CONTACT',''));p.add_argument('--independent',action='store_true');p.add_argument('--limit',type=int);p.add_argument('--retry-errors',action='store_true');a=p.parse_args()
    if a.independent and not a.contact: p.error('Provide a real project contact email or public project URL with --contact')
    out=Path(a.output)
    if len({out.resolve(),Path(a.input).resolve(),Path(a.cache).resolve()})!=3: p.error('Input, output and cache must be different files')
    df=pd.read_csv(a.input,dtype=str,keep_default_na=False)
    if df.sample_id.duplicated().any(): raise ValueError('Duplicate IDs')
    old=pd.read_csv(out,dtype=str,keep_default_na=False) if out.exists() else pd.DataFrame()
    prior={r['sample_id']:r for r in old.to_dict('records')};rows=[]
    keys=['independent_status','independent_source','independent_label','independent_website','independent_checked_at','independent_error']
    for r in df.to_dict('records'):
        prev=prior.get(r['sample_id'],{});keep=all(prev.get(k)==r.get(k) for k in ['organization_name','official_domain_candidate'])
        rows.append({**r,**assess(r),**{k:prev.get(k,'') if keep else '' for k in keys}})
    def save():
        tmp=out.with_suffix('.tmp.csv');pd.DataFrame(rows).to_csv(tmp,index=False,encoding='utf-8-sig');tmp.replace(out)
    save()
    if a.independent:
        api=API(a.cache,a.contact)
        pending=[r for r in rows if not r['independent_status'] or (a.retry_errors and r['independent_status']=='SOURCE_ERROR')]
        if a.limit is not None: pending=pending[:max(0,a.limit)]
        started=time.monotonic();count=0
        try:
            for i in range(0,len(pending),10):
                group=pending[i:i+10]; searches={}
                for r in group:
                    searches[r['sample_id']]=api.search(r['organization_name'])
                    print('Search saved:',r['sample_id'],flush=True)
                entities=api.entities([q for ids in searches.values() for q in ids])
                for r in group:
                    r.update(match(r,{q:entities[q] for q in searches[r['sample_id']]}));save();count+=1
                    print(f'[{count}/{len(pending)}] {r["sample_id"]} {r["independent_status"]} elapsed={time.monotonic()-started:.1f}s',flush=True)
        except (requests.RequestException,ValueError,KeyError,RuntimeError,KeyboardInterrupt) as e:
            print('Stopped safely:',str(e),flush=True)
        finally: api.session.close()
    print(pd.DataFrame(rows).independent_status.value_counts(dropna=False).to_string());print('Saved',out)
if __name__=='__main__': main()
