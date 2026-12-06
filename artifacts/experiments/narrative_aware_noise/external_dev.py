"""Build a byline-verified Development pool and blind short-excerpt packet."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import random
import re
from urllib.parse import urljoin
import requests
from intake import fetch,normalize
from noise import HERE,load

AUTHORS={'Jacob Sullum':338,'Terence P. Jeffrey':346,'Armstrong Williams':1033,
         'Larry Elder':330,'Jill Lawrence':633}
BASE='https://www.creators.com'
LOCAL=HERE/'local'/'external_dev'


def discover(author,feature):
    urls={}
    for page in range(1,6):
        response=requests.get(f'{BASE}/api/features/releases/{feature}/{page}',timeout=18)
        if response.status_code in (401,403,404):
            break
        response.raise_for_status()
        releases=response.json().get('releases',[])
        for row in releases:
            date=row['release_date'][:10]
            if date>'2026-12-06':
                continue
            url=urljoin(BASE,row['formatted_url'])
            urls[url]=date
        if len(urls)>=30:
            break
    return [(author,u,d) for u,d in sorted(urls.items(),key=lambda x:(x[1],x[0]),reverse=True)[:27]]


def request(spec):
    author,url,date=spec
    try:
        row,text=fetch(('development',author,url))
        para=text.split('\n\n')
        excerpt=' '.join(para[:2])
        if len(excerpt.split())>150:
            excerpt=para[0]
        if not 20<=len(excerpt.split())<=155:
            return spec,None
        row.update(date=date,excerpt_sha256=sha256(excerpt.encode()).hexdigest())
        return spec,(row,text,excerpt)
    except (ValueError,AssertionError,OSError,requests.RequestException):
        return spec,None


def run():
    records,_=load()
    author_keys=lambda labels:{tuple(normalize(a.replace('-',' '))) for a in labels}
    assert not author_keys(AUTHORS)&author_keys({r['author'] for r in records}|{'Ruben Navarrette','John Stossel'})
    with ThreadPoolExecutor(max_workers=5) as pool:
        discovered=list(pool.map(lambda pair:discover(*pair),AUTHORS.items()))
    with ThreadPoolExecutor(max_workers=8) as pool:
        retrieved=list(pool.map(request,[x for g in discovered for x in g]))
    def shingles(t):
        w=re.findall(r'\w+',t.casefold())
        return set(zip(w,w[1:],w[2:],w[3:],w[4:]))
    past=[shingles(r['text']['Original']) for r in records]
    result=[]
    failures=[]
    fresh=[]
    tallies={a:0 for a in AUTHORS}
    for spec,value in retrieved:
        if not value:
            failures.append(spec[1])
            continue
        row,body,excerpt=value
        qs=shingles(excerpt)
        overlap=max((len(qs&z)/max(1,min(len(qs),len(z))) for z in past+fresh),default=0.)
        if overlap>=.5 or tallies[row['author']]>=20:
            continue
        tallies[row['author']]+=1
        fresh.append(qs)
        row['max_excerpt_containment']=overlap
        result.append(dict(**row,body=body,excerpt=excerpt))
    LOCAL.mkdir(exist_ok=True,parents=True)
    (LOCAL/'pool.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in result),encoding='utf-8')
    manifest=[{k:v for k,v in r.items() if k not in ('body','excerpt')} for r in result]
    (HERE/'external_dev_manifest.json').write_text(json.dumps(dict(counts=tallies,records=manifest,failed=failures),indent=2),encoding='utf-8')
    rng=random.Random(1206)
    sample=[r for a in AUTHORS for r in rng.sample([r for r in result if r['author']==a],min(3,tallies[a]))]
    rng.shuffle(sample)
    (LOCAL/'blind_batch.jsonl').write_text(''.join(json.dumps(dict(review_id=f'B{i:02}',text=r['excerpt']),ensure_ascii=False)+'\n'
          for i,r in enumerate(sample,1)),encoding='utf-8')
    (LOCAL/'blind_key.json').write_text(json.dumps({f'B{i:02}':r['id'] for i,r in enumerate(sample,1)},indent=2),encoding='utf-8')
    print(tallies)

if __name__=='__main__':
    run()
