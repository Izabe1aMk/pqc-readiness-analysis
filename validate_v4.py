import argparse,json,re
from urllib.parse import urlsplit
import pandas as pd
COUNTRIES=dict(zip(['United States','Canada','Mexico','United Kingdom','France','Germany','Netherlands','Japan','India','Singapore','South Korea','Brazil','Chile','Argentina','South Africa','Nigeria','Kenya','United Arab Emirates','Sweden','Estonia','Colombia','Finland','Spain','Norway','Switzerland','Denmark','Ethiopia'],['Q30','Q16','Q96','Q145','Q142','Q183','Q55','Q17','Q668','Q334','Q884','Q155','Q298','Q414','Q258','Q1033','Q114','Q878','Q34','Q191','Q739','Q33','Q29','Q20','Q39','Q35','Q115']))
def host(s):
    s=str(s); return (urlsplit(s if '://' in s else 'https://'+s).hostname or '').lower().removeprefix('www.')
def values(e,p):
    out=[]
    for cl in e.get('claims',{}).get(p,[]):
        if cl.get('rank')=='deprecated': continue
        v=cl.get('mainsnak',{}).get('datavalue',{}).get('value')
        if isinstance(v,dict): v=v.get('id')
        if isinstance(v,str): out.append(v)
    return sorted(set(out))
def run(input_path,cache_path,output_path):
    d=pd.read_csv(input_path,keep_default_na=False); cache=json.load(open(cache_path,encoding='utf-8')); rows=[]
    for r in d.to_dict('records'):
        qids=cache.get('search:'+r['organization_name'],[]); target=host(r['official_domain_candidate']); matches=[]
        for q in qids:
            e=cache.get('entity:'+q,{})
            if any(host(w)==target for w in values(e,'P856')): matches.append(q)
        prior=re.search(r'/wiki/(Q\d+)$',r['independent_source']); prior=prior.group(1) if prior else ''
        chosen=prior if prior in matches else matches[0] if len(matches)==1 else ''
        e=cache.get('entity:'+chosen,{}) if chosen else {}
        country=values(e,'P17'); industry=values(e,'P452'); types=values(e,'P31'); expected=COUNTRIES.get(r['country'],'')
        country_status='NO_CACHED_COUNTRY' if not country else 'COUNTRY_CLAIM_MATCH' if expected in country else 'COUNTRY_CLAIM_REVIEW'
        original=r['independent_status']=='WIKIDATA_NAME_DOMAIN_MATCH'; website=r['v2_status']=='PROVISIONAL_MATCH'
        status='TWO_SOURCE_PROVISIONAL' if original and website else 'WIKIDATA_CORROBORATED_ONLY' if original else 'EXACT_DOMAIN_REVIEW' if matches else 'UNRESOLVED'
        rows.append(dict(v4_status=status,v4_exact_domain_qids=';'.join(matches),v4_candidate_qid=chosen,v4_cached_label=e.get('labels',{}).get('en',{}).get('value',''),v4_cached_websites=';'.join(values(e,'P856')),v4_country_qids=';'.join(country),v4_country_status=country_status,v4_industry_qids=';'.join(industry),v4_instance_qids=';'.join(types),v4_sector_status='INDUSTRY_CLAIM_REVIEW' if industry else 'NO_CACHED_INDUSTRY',v4_cache_status='CACHED_ENTITY' if e else 'NO_SELECTED_CACHED_ENTITY',v4_review_required=True))
    result=pd.concat([d,pd.DataFrame(rows)],axis=1); result.to_csv(output_path,index=False); print(result.v4_status.value_counts()); print(result.v4_country_status.value_counts()); print(result.v4_sector_status.value_counts()); return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',default='validation_v2.csv');p.add_argument('--cache',default='wikidata_cache.json');p.add_argument('--output',default='validation_v4.csv');a=p.parse_args();run(a.input,a.cache,a.output)
