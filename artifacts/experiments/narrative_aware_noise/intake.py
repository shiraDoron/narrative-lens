"""Collect a small, private, byline-verified external-author intake."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import random
import re
from urllib.parse import urlparse
import requests

from noise import HERE, load


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack=[]
        self.parts={'creator':[],'name':[],'articleBody':[]}
        self.in_p=False

    def handle_starttag(self,tag,attrs):
        if tag in {'div','h1','h4','p'}:
            self.stack.append((tag,dict(attrs).get('itemprop')))
        if tag=='p':
            self.in_p=True

    def handle_endtag(self,tag):
        if tag not in {'div','h1','h4','p'}:
            return
        if tag=='p' and self.in_p and any(k=='articleBody' for _,k in self.stack):
            self.parts['articleBody'].append('\n')
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                self.stack=self.stack[:i]
                break
        if tag=='p':
            self.in_p=False

    def handle_data(self,data):
        for tag,key in self.stack:
            if key in self.parts and (key!='articleBody' or self.in_p):
                self.parts[key].append(data)


def normalize(name):
    return re.sub(r'[^a-z0-9 ]','',name.lower()).split()


def fetch(args):
    split,author,url=args
    assert urlparse(url).netloc=='www.creators.com'
    res=requests.get(url,timeout=20)
    res.raise_for_status()
    raw=res.content
    final=res.url
    parser=Article()
    parser.feed(raw.decode('utf-8',errors='replace'))
    byline=' '.join(''.join(parser.parts['creator']).split())
    assert normalize(author)==normalize(re.sub(r'^By\s+','',byline,flags=re.I)), (author,byline)
    parts=[' '.join(t.split()) for t in ''.join(parser.parts['articleBody']).splitlines()]
    parts=[p for p in parts if p]
    text='\n\n'.join(p for p in parts if not p.startswith(('To find out more about','Photo credit:','Copyright ')))
    assert len(text.split())>=120
    key=sha256(url.encode()).hexdigest()[:12]
    row=dict(id=key,author=author,byline=byline,split=split,url=final,
             title=' '.join(''.join(parser.parts['name']).split()),words=len(text.split()),
             html_sha256=sha256(raw).hexdigest(),text_sha256=sha256(text.encode()).hexdigest())
    return row,text


def run():
    specs=json.loads((HERE/'sources.json').read_text(encoding='utf-8-sig'))
    rows,_=load()
    historic={tuple(re.sub(r'[^a-z0-9 ]','',r['author'].replace('-',' ').lower()).split()) for r in rows}
    assert not historic&{tuple(normalize(a)) for _,a,_ in specs}
    dev={a for s,a,_ in specs if s=='development'}
    test={a for s,a,_ in specs if s=='final_candidate'}
    assert not dev&test
    with ThreadPoolExecutor(max_workers=4) as pool:
        pairs=list(pool.map(fetch,specs))
    assert len({r['text_sha256'] for r,_ in pairs})==len(pairs)
    def shingles(text):
        words=re.findall(r'\w+',text.casefold())
        return set(zip(words,words[1:],words[2:],words[3:],words[4:]))
    def overlap(a,b):
        return len(a&b)/max(1,min(len(a),len(b)))
    past=[shingles(r['text']['Original']) for r in rows]
    fresh=[shingles(t) for _,t in pairs]
    for i,(r,_) in enumerate(pairs):
        r['max_historical_excerpt_containment_5gram']=max(overlap(fresh[i],h) for h in past)
        r['max_candidate_containment_5gram']=max(overlap(fresh[i],h) for j,h in enumerate(fresh) if i!=j)
        assert max(r['max_historical_excerpt_containment_5gram'],r['max_candidate_containment_5gram'])<.5
    local=HERE/'local'
    local.mkdir(exist_ok=True)
    # Candidate metadata is exportable. Article bodies and review copies remain local.
    (HERE/'intake_manifest.json').write_text(json.dumps([r for r,_ in pairs],indent=2),encoding='utf-8')
    (local/'intake_articles.jsonl').write_text(''.join(json.dumps(dict(**r,text=t))+'\n' for r,t in pairs),encoding='utf-8')
    private=[dict(review_id=r['id'],text=t,rater_label=None,evidence=None) for r,t in pairs]
    random.Random(602).shuffle(private)
    (local/'annotation_blind.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in private),encoding='utf-8')


if __name__=='__main__':
    run()
