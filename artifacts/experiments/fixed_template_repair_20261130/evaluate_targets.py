"""Evaluate four direct target styles on the same 20-source Train cohort."""
import csv
import hashlib
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
import random
import re

from repair import load_repaired
from run import load_features, matrix, measures, model, np, SEEDS

HERE=Path(__file__).resolve().parent
ARMS=('Original','Academic','News','Simple','FewShot')
AUTHOR_PHRASE=re.compile(r'\b(?:the author|in the author.s (?:view|assessment|judgment)|according to the author)\b',re.I)
WORD=re.compile(r"\b[\w'’]+\b")
NUMBER=re.compile(r'\b\d+(?:[.,]\d+)*\b')


def phrases(texts, minimum=5):
    # Document-frequency threshold. Detect repeated surface phrasing without using labels.
    counts=Counter()
    for text in texts:
        words=[m.group().casefold() for m in WORD.finditer(text)]
        counts.update(set(tuple(words[i:i+n]) for n in (3,4,5) for i in range(len(words)-n+1)))
    return {span for span,n in counts.items() if n>=minimum}


def feature_set(rows,train,kind,feat,arms=ARMS,minimum=5):
    pool=set().union(*(phrases([r['text'][a] for r in rows],minimum) for a in arms)) if kind=='ngram' else set()
    def transform(text):
        if kind=='author_phrase':
            text=AUTHOR_PHRASE.sub('',text)
        if kind=='ngram':
            # Preserve remaining punctuation features after removing spans.
            tokens=list(WORD.finditer(text))
            words=[m.group().casefold() for m in tokens]
            used=set()
            for n in (5,4,3):
                for i in range(len(words)-n+1):
                    idx=set(range(i,i+n))
                    if not idx&used and tuple(words[i:i+n]) in pool:
                        used.update(idx)
            pieces=[]
            cursor=0
            for i,t in enumerate(tokens):
                if i not in used:
                    continue
                pieces.append(text[cursor:t.start()])
                cursor=t.end()
            text=' '.join(pieces+[text[cursor:]])
        return feat(text)
    baseline=np.array([transform(r['text']['Original']) for r in train])
    scale=baseline.std(axis=0)
    scale[scale==0]=1
    arr={a:np.array([transform(r['text'][a]) for r in rows])/scale for a in arms}
    def distance(x,y):
        return float(np.linalg.norm(x-y)/np.sqrt(len(scale)))
    out={}
    for a,x in arr.items():
        inter=[distance(x[i],x[j]) for i,j in combinations(range(len(rows)),2)
               if rows[i]['author']!=rows[j]['author']]
        out[a]=dict(pair=float(np.mean([distance(x[i],x[j]) for i,j in combinations(range(len(rows)),2)])),
            cross_author=float(np.mean(inter)),
            from_source=float(np.mean([distance(x[i],arr['Original'][i]) for i in range(len(x))])))
    vectors={(r['id'],a):arr[a][i] for i,r in enumerate(rows) for a in arms}
    return out,vectors,pool


def generate():
    with (HERE/'target_rewrites.tsv').open(encoding='utf-8-sig',newline='') as f:
        variants={(pid,arm):text for pid,arm,text in csv.reader(f,delimiter='\t')}
    ids=json.loads((HERE/'direct20_source_map.json').read_text())
    assert set(variants)=={(pid,a) for pid in ids for a in ARMS[1:]}
    train,_=load_repaired()
    reverse={v:k for k,v in ids.items()}
    rows=[r for r in train if r['id'] in reverse]
    outside=[r for r in train if r['id'] not in reverse]
    assert len(rows)==20 and len(outside)==76
    payload=[]
    numeric={}
    for row in rows:
        pid=reverse[row['id']]
        original=row['text']['Original']
        for arm in ARMS[1:]:
            target=variants[pid,arm]
            row['text'][arm]=target
            payload.append((pid,arm,original,target))
            numeric[f'{pid}/{arm}']=sorted(set(NUMBER.findall(original))^set(NUMBER.findall(target)))
    random.Random(20261201).shuffle(payload)
    with (HERE/'target_model2_blind.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(('review_id','source','candidate'))
        w.writerows((f'T{i:03}',src,tgt) for i,(_,_,src,tgt) in enumerate(payload,1))
    (HERE/'target_model2_key.json').write_text(json.dumps(
        {f'T{i:03}':dict(source=pid,arm=a) for i,(pid,a,_,_) in enumerate(payload,1)},indent=2),encoding='utf-8')
    feat,_=load_features()
    style={}
    labels=sorted({r['author'] for r in train})
    authors=[r['author'] for r in rows]
    assert set(authors)<={r['author'] for r in outside}
    audit={}
    for kind in ('full','author_phrase','ngram'):
        style[kind],vectors,removed=feature_set(rows,train,kind,feat)
        if kind=='full':
            folds=[([r for r in rows if r['author']!=a],[r for r in rows if r['author']==a])
                   for a in sorted(set(authors))]
            narrative=matrix(folds,ARMS,vectors,'style')
            narrative.pop('predictions')
            for seed in SEEDS:
                clf=model('style',seed)
                clf.fit([feat(r['text']['Original']) for r in outside],[r['author'] for r in outside])
                for a in ARMS:
                    pred=clf.predict([feat(r['text'][a]) for r in rows])
                    audit.setdefault(a,[]).append(dict(seed=seed,**measures(authors,pred,labels)))
    (HERE/'target_results.json').write_text(json.dumps(dict(n=20,authors=len(set(authors)),style=style,
        author=audit,narrative_style=narrative,numeric=numeric,removed_ngrams=sorted(removed),
        fewshot_sha256=hashlib.sha256((HERE/'TARGET_FEWSHOT.md').read_bytes()).hexdigest()),indent=2),encoding='utf-8')


if __name__=='__main__':
    generate()
