import re, unicodedata
from urllib.parse import urlsplit
import pandas as pd

LEGAL={'limited','ltd','inc','incorporated','corporation','corp','company','llc','plc','ag','sa','gmbh','co'}

def normalize(s):
    s=unicodedata.normalize('NFKD',str(s).casefold())
    s=''.join(c for c in s if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[^\W_]+',s))

def identity(r):
    if str(r.get('response_code')) not in ('200','200.0') or str(r.get('html')).lower()!='true': return 'REVIEW_NO_USABLE_HTML',''
    host=(urlsplit(str(r.get('final_url',''))).hostname or '').lower().removeprefix('www.')
    if host!=str(r.official_domain_candidate).lower().removeprefix('www.'): return 'REVIEW_REDIRECT',''
    name=normalize(r.organization_name); tokens=name.split()
    while tokens and tokens[-1] in LEGAL: tokens.pop()
    short=' '.join(tokens)
    # Exact normalized phrase or legal-suffix-stripped phrase; no single generic-token match.
    for field in ['structured_org_names','og_site_name','page_title','og_title','first_h1']:
        val=' '+normalize(r.get(field,''))+' '
        for candidate in [name,short]:
            if len(candidate)>=5 and (len(candidate.split())>=2 or candidate not in {'banking','hospital','university','insurance','energy','company','school','government','retail','transport','technology'}) and ' '+candidate+' ' in val:
                return 'PROVISIONAL_NAME_MATCH',field
    return 'REVIEW',''

def run(out,base):
    df=pd.read_csv(out/'sampled.csv').merge(pd.read_csv(out/'website_evidence.csv'),on='official_domain_candidate',how='left',validate='one_to_one')
    results=[identity(r) for _,r in df.iterrows()]
    df['identity_validation']=[v[0] for v in results]; df['identity_evidence_field']=[v[1] for v in results]
    df['country_validation']='WIKIDATA_CLAIM_ONLY'; df['sector_validation']='WIKIDATA_CLASS_ONLY'
    df['metadata_status']=df.identity_validation.map(lambda x:'PARTIALLY_VERIFIED' if x=='PROVISIONAL_NAME_MATCH' else 'UNRESOLVED')
    df.to_csv(out/'metadata_review.csv',index=False)
    pd.concat([pd.read_csv(base),df],ignore_index=True).to_csv(out/'expanded_candidates.csv',index=False)
    print(df.metadata_status.value_counts().to_string(),flush=True)
