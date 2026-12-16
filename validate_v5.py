"""Conservative offline metadata audit. Never changes original candidate metadata."""
import argparse,json,re
from pathlib import Path
from urllib.parse import urlsplit
import pandas as pd
from validate_v4 import COUNTRIES,host,values
# Narrow semantic mapping; generic company/financial services types deliberately omitted.
MAP={
'Banking and finance': {'Q22687','Q806718'},
'Healthcare': {'Q16917','Q31207','Q42240'},
'Education': {'Q3918','Q8434','Q38723'},
'Energy': {'Q862571','Q1326624'},
'Government': {'Q35798','Q2659904'},
'Technology': {'Q880371','Q7397','Q11661','Q2425052'},
'Telecommunications': {'Q418','Q11371'},
'Insurance': {'Q43183','Q2518196','Q2143354'},
'Retail and e-commerce': {'Q126793','Q484847','Q507619'},
'Transport and logistics': {'Q46970','Q177777','Q7590','Q765633'},
}
def run(inp,cachefile,out):
 d=pd.read_csv(inp,keep_default_na=False); cache=json.loads(Path(cachefile).read_text(encoding='utf-8')); rows=[]
 for r in d.to_dict('records'):
  q=r['v4_candidate_qid']; e=cache.get('entity:'+q,{}) if q else {}; ids=set(values(e,'P31')+values(e,'P452')); sectors={s for s,qs in MAP.items() if ids & qs}; expected=COUNTRIES.get(r['country']); countries=set(values(e,'P17'))
  identity={'TWO_SOURCE_PROVISIONAL':'TWO_SOURCE_PROVISIONAL','WIKIDATA_CORROBORATED_ONLY':'SINGLE_SOURCE','EXACT_DOMAIN_REVIEW':'DOMAIN_ONLY','UNRESOLVED':'UNRESOLVED'}[r['v4_status']]
  c='NO_EVIDENCE' if not countries or not expected else 'MATCH' if countries=={expected} else 'MULTIPLE_COUNTRIES' if expected in countries else 'CONFLICT'
  s='NO_MAPPED_EVIDENCE' if not sectors else 'MATCH' if sectors=={r['sector']} else 'MULTIPLE_SECTORS' if r['sector'] in sectors else 'REVIEW_DIFFERENT_SECTOR'
  # A domain-only candidate is not a confirmed entity; its claims cannot verify metadata.
  good=identity=='TWO_SOURCE_PROVISIONAL' and bool(e) and c=='MATCH' and s=='MATCH'
  status='CONFLICT_REVIEW' if c=='CONFLICT' or s=='REVIEW_DIFFERENT_SECTOR' else 'PROVISIONALLY_CORROBORATED' if good else 'UNRESOLVED' if identity=='UNRESOLVED' else 'PARTIAL_REVIEW'
  notes=[]
  if identity!='TWO_SOURCE_PROVISIONAL': notes.append('Confirm entity identity with official or registry source')
  if not e: notes.append('Selected entity absent from cache')
  if c!='MATCH': notes.append('Confirm country definition and country evidence')
  if s!='MATCH': notes.append('Confirm sector using independent industry evidence')
  if good: notes.append('Provisional only: source claims and sector mapping need human audit')
  rows.append(dict(identity_validation=identity,country_validation=c,sector_validation=s,verified_country=r['country'] if good else '',verified_sector=r['sector'] if good else '',metadata_source_url='https://www.wikidata.org/wiki/'+q if e else '',metadata_review_notes='; '.join(notes),metadata_status=status,v5_sector_candidates=';'.join(sorted(sectors)),v5_sector_evidence_qids=';'.join(sorted(ids & set().union(*MAP.values())))))
 result=pd.concat([d,pd.DataFrame(rows)],axis=1); result.to_csv(out,index=False); review=result[result.metadata_status!='PROVISIONALLY_CORROBORATED']; review[['sample_id','organization_name','official_domain_candidate','country','sector','identity_validation','country_validation','sector_validation','metadata_source_url','metadata_review_notes','metadata_status']].to_csv(Path(out).with_name('v5_metadata_review.csv'),index=False)
 for col in ['metadata_status','country_validation','sector_validation']: print(col,result[col].value_counts().to_dict())
 print('Rows:',len(result),'Columns:',len(result.columns),'Review:',len(review))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--input',default='validation_v4.csv');p.add_argument('--cache',default='wikidata_cache.json');p.add_argument('--output',default='validation_v5.csv');a=p.parse_args();run(a.input,a.cache,a.output)
