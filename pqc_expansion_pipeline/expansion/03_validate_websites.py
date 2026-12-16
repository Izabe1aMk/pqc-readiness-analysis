"""Collect bounded, public HTML metadata; never execute page scripts or fetch assets."""
import json, time, socket, ipaddress
from urllib.parse import urlsplit, urljoin
from urllib.robotparser import RobotFileParser
import pandas as pd
import requests
from bs4 import BeautifulSoup

MAX_BYTES=262144
AGENT='UFAR-PQC-research'

def public_https(url):
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError('Not an eligible public HTTPS URL')
    addresses=socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Non-public address refused')
    return p

def norm_host(url):
    return (urlsplit(url).hostname or '').lower().removeprefix('www.').rstrip('.')

def bounded(r):
    b=bytearray()
    for chunk in r.iter_content(8192):
        b.extend(chunk[:MAX_BYTES-len(b)])
        if len(b)>=MAX_BYTES: break
    return bytes(b)

def allowed(session,url):
    p=public_https(url); robots=f'https://{p.netloc}/robots.txt'
    with session.get(robots,timeout=(8,12),stream=True,allow_redirects=False) as r:
        if r.status_code in (404,410): return True
        if r.status_code!=200: return False
        parser=RobotFileParser(); parser.parse(bounded(r).decode('utf-8',errors='replace').splitlines())
        return parser.can_fetch(AGENT,url)

def parse_html(body):
    soup=BeautifulSoup(body,'html.parser')
    def meta(key):
        t=soup.find('meta',attrs={'property':key}) or soup.find('meta',attrs={'name':key})
        return str(t.get('content',''))[:300] if t else ''
    def text(tag): return tag.get_text(' ',strip=True)[:300] if tag else ''
    names=[]
    def walk(obj):
        if isinstance(obj,dict):
            types=obj.get('@type',[]); types=[types] if isinstance(types,str) else types
            if isinstance(types,list) and any(str(t).endswith(('Organization','Corporation','BankOrCreditUnion','InsuranceAgency','EducationalOrganization','Hospital','LocalBusiness','GovernmentOrganization')) for t in types):
                if isinstance(obj.get('name'),str): names.append(obj['name'][:200])
            if '@graph' in obj: walk(obj['@graph'])
        elif isinstance(obj,list):
            for v in obj[:50]: walk(v)
    for t in soup.find_all('script',type='application/ld+json',limit=20):
        try: walk(json.loads(t.get_text()))
        except (ValueError,RecursionError): pass
    return {'page_title':text(soup.title),'og_site_name':meta('og:site_name'),'og_title':meta('og:title'), 'first_h1':text(soup.find('h1')),'structured_org_names':' | '.join(names[:10])}

def fetch(session,url,expected):
    for _ in range(4):
        public_https(url)
        if norm_host(url)!=expected: return {'error':'External redirect requires manual review','html':False}
        if not allowed(session,url): return {'error':'Robots permission unavailable or disallowed','html':False}
        with session.get(url,timeout=(8,15),stream=True,allow_redirects=False) as r:
            if r.status_code in (301,302,303,307,308):
                if not r.headers.get('Location'): return {'error':'Redirect missing location','html':False}
                url=urljoin(url,r.headers['Location']); continue
            result={'response_code':r.status_code,'final_url':url,'html':'html' in r.headers.get('Content-Type','').lower()}
            if r.status_code==200 and result['html']: result.update(parse_html(bounded(r)))
            return result
    return {'error':'Redirect limit reached','html':False}

def run(out,contact):
    df=pd.read_csv(out/'sampled.csv'); path=out/'website_cache_v3.json'
    cache=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    with requests.Session() as session:
        session.headers['User-Agent']=f'{AGENT}/3.0 ({contact})'
        for i,r in enumerate(df.itertuples(index=False),1):
            h=r.official_domain_candidate; url=str(r.official_website_source)
            if url.startswith('http://'): url='https://'+url[7:]
            key=json.dumps([h,url]); print(f'Website {i}/{len(df)}',flush=True)
            if key not in cache:
                try: cache[key]=fetch(session,url,h.lower().removeprefix('www.').rstrip('.'))
                except (requests.RequestException,ValueError,OSError,RecursionError) as e: cache[key]={'error':type(e).__name__,'html':False}
                tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(cache,ensure_ascii=False),encoding='utf-8'); tmp.replace(path); time.sleep(2)
    rows=[]
    for r in df.itertuples(index=False):
        h=r.official_domain_candidate; url=str(r.official_website_source)
        if url.startswith('http://'): url='https://'+url[7:]
        rows.append({'official_domain_candidate':h,**cache[json.dumps([h,url])]})
    evidence=pd.DataFrame(rows)
    for c in ['response_code','final_url','html','page_title','og_site_name','og_title','first_h1','structured_org_names','error']:
        if c not in evidence: evidence[c]=''
    evidence.to_csv(out/'website_evidence.csv',index=False)
