import json, time, random
from pathlib import Path
from urllib.parse import urlsplit
import requests
import pandas as pd

CLASSES={'Banking and finance':['Q22687'],'Healthcare':['Q16917'],'Government':['Q327333'],'Technology':['Q1058914'],'Telecommunications':['Q2401749'],'Energy':['Q1341478','Q1326624','Q14941854'],'Education':['Q3918'],'Insurance':['Q2143354','Q563787'],'Retail and e-commerce':['Q507619','Q213441'],'Transport and logistics':['Q46970','Q1468664']}
# Preserve the original project's regional classification, including Mexico.
COUNTRIES={
 'North America':[('Q30','US','United States'),('Q16','CA','Canada'),('Q96','MX','Mexico')],
 'Europe':[('Q142','FR','France'),('Q145','GB','United Kingdom'),('Q183','DE','Germany'),('Q55','NL','Netherlands'),('Q34','SE','Sweden'),('Q29','ES','Spain'),('Q39','CH','Switzerland'),('Q33','FI','Finland'),('Q20','NO','Norway'),('Q35','DK','Denmark'),('Q191','EE','Estonia')],
 'Asia':[('Q17','JP','Japan'),('Q668','IN','India'),('Q334','SG','Singapore'),('Q884','KR','South Korea')],
 'Latin America':[('Q155','BR','Brazil'),('Q298','CL','Chile'),('Q414','AR','Argentina'),('Q739','CO','Colombia')],
 'Africa and Middle East':[('Q258','ZA','South Africa'),('Q1033','NG','Nigeria'),('Q114','KE','Kenya'),('Q878','AE','United Arab Emirates'),('Q115','ET','Ethiopia')]
}
COLS=['organization_name','official_domain_candidate','official_website_source','country','region','sector','wikidata_qid','discovery_directory_url','discovery_class','country_iso']

def request(session, query):
    for attempt in range(3):
        try:
            r=session.get('https://query.wikidata.org/sparql',params={'query':query,'format':'json'},timeout=(15,75))
            r.raise_for_status()
            return r.json()['results']['bindings']
        except (requests.RequestException,ValueError,KeyError) as exc:
            status=getattr(getattr(exc,'response',None),'status_code',None)
            print(f'  Attempt {attempt+1}/3 failed: {status or type(exc).__name__}',flush=True)
            if status and status not in (429,500,502,503,504): raise
            if attempt==2: raise
            retry=getattr(getattr(exc,'response',None),'headers',{}).get('Retry-After','')
            time.sleep(max(5*2**attempt,int(retry) if retry.isdigit() else 0))

def make_query(kind,country,limit,offset):
    return f'''SELECT ?org ?website ?orgLabel WHERE {{
      {{ SELECT DISTINCT ?org ?website WHERE {{
        ?org wdt:P31 wd:{kind}; wdt:P17 wd:{country}; wdt:P856 ?website.
      }} ORDER BY ?org ?website LIMIT {limit} OFFSET {offset} }}
      OPTIONAL {{ ?org rdfs:label ?orgLabel. FILTER(LANG(?orgLabel) = "en") }}
    }}'''

def run(out,quota,contact):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    cache=out/'discovery_checkpoints_v2'; cache.mkdir(exist_ok=True)
    session=requests.Session(); session.headers['User-Agent']=f'UFAR-PQC-research/2.0 ({contact})'
    base=out.parent.parent/'collection'/'pilot'/'validation_v5_reviewed.csv'
    old=set()
    norm=lambda h:str(h).lower().removeprefix('www.').rstrip('.')
    if base.exists(): old=set(pd.read_csv(base).official_domain_candidate.map(norm))
    all_rows=[]; failures=[]
    limit=100; target=max(5,quota*3)
    for sector_index,(sector,kinds) in enumerate(CLASSES.items()):
        for region,countries in COUNTRIES.items():
            rows=[]; seen=set(); ids=set()
            # Rotate country order by sector; avoid filling a regional pool from one country.
            shift=sector_index % len(countries)
            countries=countries[shift:]+countries[:shift]
            per_country_cap=max(5,quota*2)
            country_counts={}
            def enough():
                return len(rows)>=target and len(country_counts)>=min(2,len(countries))
            print(f'[{sector} / {region}] target pool {target}',flush=True)
            for offset in (0,100,200):
                for cq,iso,country in countries:
                    for kind in kinds:
                        if enough() or country_counts.get(country,0)>=per_country_cap: break
                        path=cache/f'{kind}_{cq}_{limit}_{offset}.json'
                        print(f'  {country}, {kind}, offset {offset}',flush=True)
                        try:
                            if path.exists(): bindings=json.loads(path.read_text(encoding='utf-8'))
                            else:
                                bindings=request(session,make_query(kind,cq,limit,offset))
                                tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(bindings),encoding='utf-8'); tmp.replace(path)
                                time.sleep(2)
                        except (requests.RequestException,ValueError,KeyError) as exc:
                            failures.append(dict(sector=sector,region=region,country=country,kind=kind,offset=offset,error=str(exc)[:250])); continue
                        for b in bindings:
                            if country_counts.get(country,0)>=per_country_cap: break
                            v=lambda k:b.get(k,{}).get('value','')
                            try: u=urlsplit(v('website')); h=norm(u.hostname or '')
                            except ValueError: continue
                            qid=v('org').split('/')[-1]
                            if u.scheme not in ('http','https') or not h or not v('orgLabel') or h in old or h in seen or qid in ids: continue
                            seen.add(h); ids.add(qid)
                            country_counts[country]=country_counts.get(country,0)+1
                            rows.append(dict(organization_name=v('orgLabel'),official_domain_candidate=h,official_website_source=v('website'),country=country,region=region,sector=sector,wikidata_qid=qid,discovery_directory_url=v('org'),discovery_class='http://www.wikidata.org/entity/'+kind,country_iso=iso))
                    if enough(): break
                if enough(): break
            all_rows.extend(rows)
            print(f'  Pool: {len(rows)}; desired sample: {quota}',flush=True)
            pd.DataFrame(all_rows,columns=COLS).to_csv(out/'discovered.csv',index=False)
            pd.DataFrame(failures,columns=['sector','region','country','kind','offset','error']).to_csv(out/'discovery_errors.csv',index=False)
    if not all_rows: raise RuntimeError('No candidates discovered; inspect discovery_errors.csv and rerun.')
    print(f'Discovery complete: {len(all_rows)} pool rows, {len(failures)} failed queries.',flush=True)
