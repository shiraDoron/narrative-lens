"""Identify contiguous Development excerpts independently of classifier outputs."""
import json,re,random
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
INPUT=HERE.parent/'narrative_aware_noise'/'local'/'external_dev'/'pool.jsonl'
LOCAL=HERE/'local'
LIMITS=(55,145)
SENT=re.compile(r'(?<=[.!?])\s+(?=[A-Z“"])')

def choose(body):
    paras=list(re.finditer(r'\S.*?(?=\n\n|\Z)',body,re.S))
    options=[(paras[i].start(),paras[j].end(),'paragraph')
             for i in range(len(paras)) for j in range(i,min(i+3,len(paras)))]
    for para in paras:
        s=para.group()
        starts=[0]+[m.end() for m in SENT.finditer(s)]
        ends=[m.start() for m in SENT.finditer(s)]+[len(s)]
        options.extend((para.start()+a,para.start()+b,'sentence')
                       for i,a in enumerate(starts) for b in ends[i:])
    return next(((a,b,k) for a,b,k in options if LIMITS[0]<=len(body[a:b].split())<=LIMITS[1]),None)

def run():
    rows=[json.loads(x) for x in INPUT.read_text(encoding='utf-8').splitlines()]
    assert len(rows)==100 and len({r['author'] for r in rows})==5 and all(r['split']=='development' for r in rows)
    random.Random(1206).shuffle(rows)
    records=[]
    failures=0
    for i,r in enumerate(rows,1):
        idx=choose(r['body'])
        if idx is None:
            failures+=1
            continue
        a,b,rule=idx
        excerpt=r['body'][a:b]
        sentences=SENT.split(excerpt.replace('\n\n',' '))
        records.append(dict(id=f'D{i:03}',source=r['id'],author=r['author'],url=r['url'],date=r['date'],start=a,end=b,
              window=rule,text=excerpt,sentences=sentences))
    (LOCAL/'external100_selected.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    (LOCAL/'external100_blind.jsonl').write_text(''.join(json.dumps({k:r[k] for k in ('id','text','sentences')},ensure_ascii=False)+'\n'
                  for r in records),encoding='utf-8')
    (HERE/'external_selection.json').write_text(json.dumps(dict(n=len(rows),selected=len(records),failures=failures,methods=Counter(r['window'] for r in records)),indent=2),encoding='utf-8')

if __name__=='__main__':
    run()
