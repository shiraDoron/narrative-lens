"""Evaluate the selected historical three-example prompt over 96 Train excerpts."""
import csv
import json
from itertools import combinations
import random
import re
from statistics import mean

from evaluate_targets import feature_set
from repair import HERE, load_repaired
import evaluate as prior
from run import load_features, matrix, model, measures, SEEDS, StratifiedGroupKFold

ARMS=('Original','Uniform','Soft','Strict','FewShot')
NUMBER=re.compile(r'\b\d+(?:[.,]\d+)*\b')


def retrain(rows,vectors):
    y=[r['author'] for r in rows]
    groups=[r['group'] for r in rows]
    labels=sorted(set(y))
    output={a:[] for a in ARMS}
    for seed in SEEDS:
        folds=list(StratifiedGroupKFold(5,shuffle=True,random_state=seed).split(rows,y,groups))
        for a in ARMS:
            pred={}
            for fit,test in folds:
                assert not {groups[i] for i in fit}&{groups[i] for i in test}
                estimator=model('style',seed)
                estimator.fit([vectors[rows[i]['id'],a] for i in fit],[y[i] for i in fit])
                pred.update(zip(test,estimator.predict([vectors[rows[i]['id'],a] for i in test])))
            output[a].append(dict(seed=seed,**measures(y,[pred[i] for i in range(len(y))],labels)))
    return output


def run():
    train,_=load_repaired()
    original_ids=json.loads((HERE/'direct20_source_map.json').read_text())
    with (HERE/'target_rewrites.tsv').open(encoding='utf-8-sig',newline='') as f:
        historical={original_ids[p]:s for p,a,s in csv.reader(f,delimiter='\t') if a=='FewShot'}
    with (HERE/'fs96_new.tsv').open(encoding='utf-8-sig',newline='') as f:
        new={int(i):s for i,s in csv.reader(f,delimiter='\t')}
    assert len(historical)==20 and set(new)==set(range(1,77))
    added=sorted((r for r in train if r['id'] not in historical),key=lambda r:r['id'])
    assert len(added)==76 and len(train)==96
    complete={**historical,**{r['id']:new[i] for i,r in enumerate(added,1)}}
    numeric={}
    records=[]
    for r in train:
        src=r['text']['Original']
        s=complete[r['id']]
        r['text']['FewShot']=s
        records.append(dict(source_id=r['id'],original=src,rewrite=s,existing=r['id'] in historical))
        numeric[r['id']]=sorted(set(NUMBER.findall(src))^set(NUMBER.findall(s)))
    (HERE/'fs96_rewrites.jsonl').write_text(
        ''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    blind=records.copy()
    random.Random(20261202).shuffle(blind)
    with (HERE/'fs96_blind.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(('review_id','source','candidate'))
        w.writerows((f'X{i:03}',r['original'],r['rewrite']) for i,r in enumerate(blind,1))
    (HERE/'fs96_review_key.json').write_text(json.dumps(
        {f'X{i:03}':r['source_id'] for i,r in enumerate(blind,1)},indent=2),encoding='utf-8')
    authors=sorted({r['author'] for r in train})
    folds=[([r for r in train if r['author']!=a],[r for r in train if r['author']==a]) for a in authors]
    feat,_=load_features()
    style={}
    author={}
    for kind in ('full','author_phrase','ngram'):
        style[kind],vectors,spans=feature_set(train,train,kind,feat,arms=ARMS,minimum=24)
        author[kind]=retrain(train,vectors)
        if kind=='full':
            narrative_style=matrix(folds,ARMS,vectors,'style')
    payload=dict(n=len(train),authors=len(authors),numeric=numeric,style=style,author=author,
        removed_ngrams=sorted(spans),text=matrix(folds,ARMS,{},'text'),narrative_style=narrative_style)
    prior.save_matrix(payload,HERE/'fs96_results')


if __name__=='__main__':
    (HERE/'fs96_results').mkdir(exist_ok=True)
    run()
