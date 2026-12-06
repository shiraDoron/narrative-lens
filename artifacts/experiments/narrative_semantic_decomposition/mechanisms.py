"""Audit the 23 Original errors and compare the two fixed models on identical text."""
import csv
import json
import re
from pathlib import Path
import sys

import joblib
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import HERE as NOISE,OLD,SEEDS,load,digest

TOKEN=re.compile(r'(?u)\b\w\w+\b')
QUOTE=re.compile(r'"([^"]+)"|“([^”]+)”')
CUES=re.compile(r'\b(?:not|never|deny|dispute|criticize|reject|oppose|claims?|says?)\b',re.I)


def pieces(clf,text):
    tf,lr=clf.steps[0][1],clf.steps[1][1]
    terms=tf.get_feature_names_out()
    vec=tf.transform([text]).tocoo()
    return {terms[j]:float(x) for j,x in zip(vec.col,vec.data)},dict(zip(terms,lr.coef_[0])),float(lr.intercept_[0])


def token_probe(text,tf_weights):
    match=list(TOKEN.finditer(text))
    quote_ranges=[m.span() for m in QUOTE.finditer(text)]
    candidates=[]
    for i,m in enumerate(match):
        word=m.group().casefold()
        for n in (1,2):
            if i+n>len(match):
                continue
            k=' '.join(t.group().casefold() for t in match[i:i+n])
            if k not in tf_weights:
                continue
            lo,hi=m.start(),match[i+n-1].end()
            inside=any(a<=lo<hi<=b for a,b in quote_ranges)
            context=text[max(0,lo-65):lo]
            preceding=bool(CUES.search(context))
            candidates.append((abs(tf_weights[k]),lo,hi,k,inside,preceding))
    return sorted(candidates,reverse=True)


def run():
    p=NOISE/'local'/'models'
    manifest=json.loads((NOISE/'frozen_models_manifest.json').read_text())
    assert all(digest(p/name)==h for name,h in manifest['files'].items())
    base=joblib.load(p/f'Original-{SEEDS[0]}.joblib')
    new=joblib.load(p/f'FewShot-{SEEDS[0]}.joblib')
    data=[r for r in load()[0] if r['split']=='val']
    with (NOISE/'local'/'deep'/'error_text_review.tsv').open(encoding='utf-8-sig',newline='') as f:
        notes={r['id']:r for r in csv.DictReader(f,delimiter='\t')}
    ledger=[]
    for row in data:
        text=row['text']['Original']
        x,w,b=pieces(base,text)
        z,v,c=pieces(new,text)
        products={k:t*w[k] for k,t in x.items()}
        orig=float(base.decision_function([text])[0])
        few=float(new.decision_function([text])[0])
        assert np.isclose(orig,b+sum(products.values()))
        assert np.isclose(few,c+sum(t*v[k] for k,t in z.items()))
        # Split the product difference symmetrically into changes of representation and weights.
        shared=set(x)|set(z)
        term_changes={}
        for k in shared:
            t,s=x.get(k,0.),z.get(k,0.)
            a,d=w.get(k,0.),v.get(k,0.)
            term_changes[k]=(float((s-t)*(a+d)/2),float((d-a)*(s+t)/2))
        rep=sum(x[0] for x in term_changes.values())
        weights=sum(x[1] for x in term_changes.values())
        assert np.isclose(rep+weights+c-b,few-orig)
        pool=token_probe(text,products)
        picked={}
        for a in pool:
            _,lo,hi,k,quoted,recent=a
            tag='quoted' if quoted else 'near_scope_cue' if recent else 'other'
            picked.setdefault(tag,a)
        probes=[]
        for tag,(_,lo,hi,k,quote,preceding) in picked.items():
            modified=text[:lo]+text[hi:]
            margin=float(base.decision_function([modified])[0])
            probes.append(dict(tag=tag,span=[lo,hi],feature=k,exact_contribution=products[k],
                               delta=margin-orig,flipped=(margin>=0)!=(orig>=0)))
        predicted=base.classes_[int(orig>=0)]
        after=new.classes_[int(few>=0)]
        ledger.append(dict(id=row['id'],text=text,label=row['label'],label_quality='provisional historical',
            case_reading=notes.get(row['id']),predicted=predicted,after=after,original_logit=orig,
            fewshot_training_logit=few,partition=dict(representation=rep,weight=weights,intercept=c-b),
            features=sorted([(k,*v) for k,v in term_changes.items()],key=lambda y:abs(y[1]+y[2]),reverse=True)[:12],
            probes=probes))
    fixed=[r for r in ledger if r['label']!=r['predicted'] and r['label']==r['after']]
    errors=[r for r in ledger if r['label']!=r['predicted']]
    assert len(fixed)==6 and len(errors)==23
    aggregate={}
    for name,group in [('error',errors),('correct',[r for r in ledger if r not in errors])]:
        aggregate[name]={}
        for tag in ('quoted','near_scope_cue','other'):
            probes=[p for r in group for p in r['probes'] if p['tag']==tag]
            aggregate[name][tag]=dict(n=len(probes),flips=sum(p['flipped'] for p in probes),
                mean_abs_logit_delta=float(np.mean([abs(p['delta']) for p in probes])) if probes else None)
    (HERE/'local'/'mechanisms.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf-8')
    (HERE/'mechanism_results.json').write_text(json.dumps(dict(occlusion=aggregate,corrected=[dict(
       **{k:r[k] for k in ('id','label','original_logit','fewshot_training_logit','partition')}) for r in fixed],
       harmed=sum(r['label']==r['predicted'] and r['label']!=r['after'] for r in ledger)),indent=2),encoding='utf-8')


if __name__=='__main__':
    run()
