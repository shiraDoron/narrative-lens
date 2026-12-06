"""Author-held-out occlusion, cautious adaptive editing and paired logistic training."""
import argparse
import csv
import json
import re
from pathlib import Path
from collections import Counter

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.sparse import vstack
from sklearn.metrics import f1_score
from noise import HERE, OLD, SEEDS, RULES, classification, load, model, neutralize

LABELS=['Left-wing','Right-wing']
SENT=re.compile(r"(?<=[.!?])\s+(?=[A-Z“\"])")
META=re.compile(r"^(?:To be clear|For the record),\s+",re.I)


def candidate(text, name):
    if name=='editorial_leadin':
        m=META.match(text)
        if m and not any(q in text for q in '?"“”'):
            rest=text[m.end():]
            # Only a sentence-initial case change; no removal inside the claim.
            if rest and rest[0].isalpha():
                return rest[0].upper()+rest[1:]
        return text
    return neutralize(text,(name,))[0]


def outcome(clf,text):
    margin=float(clf.decision_function([text])[0])
    return LABELS[int(margin>=0)],float(expit(margin)),margin


def explain(clf,text):
    tf,lr=clf.steps[0][1],clf.steps[1][1]
    row=tf.transform([text]).tocoo()
    names=tf.get_feature_names_out()
    weights=[(str(names[j]),float(x*lr.coef_[0,j])) for j,x in zip(row.col,row.data)]
    margins=outcome(clf,text)[2]
    assert np.isclose(lr.intercept_[0]+sum(w for _,w in weights),margins)
    spans=[s for s in SENT.split(text) if s.strip()]
    removed=[' '.join(spans[:i]+spans[i+1:]) for i in range(len(spans))] if len(spans)>1 else []
    deltas=(clf.decision_function(removed)-margins).tolist() if removed else []
    return dict(logit=margins,intercept=float(lr.intercept_[0]),
                up=sorted((z for z in weights if z[1]>0),key=lambda x:-x[1])[:8],
                down=sorted((z for z in weights if z[1]<0),key=lambda x:x[1])[:8],
                sentence_occlusion=[dict(index=i+1,delta_logit=d) for i,d in enumerate(deltas)],
                single_sentence_abstention=len(spans)==1)


def choose_policy(train, rules, seed):
    # Hyperparameters fixed in advance; learn allowable rules only from training author folds.
    evidence={a:dict(writers=set(),fixed=0,harmed=0) for a in rules}
    for author in sorted({r['author'] for r in train}):
        fit=[r for r in train if r['author']!=author]
        eval_rows=[r for r in train if r['author']==author]
        if len({r['label'] for r in fit})<2:
            continue
        clf=model('text',seed).fit([r['original'] for r in fit],[r['label'] for r in fit])
        for r in eval_rows:
            before=outcome(clf,r['original'])[0]==r['label']
            for a in rules:
                edited=candidate(r['original'],a)
                if edited==r['original']:
                    continue
                after=outcome(clf,edited)[0]==r['label']
                s=evidence[a]
                s['writers'].add(author)
                s['fixed']+=int(after and not before)
                s['harmed']+=int(before and not after)
    for s in evidence.values():
        s['writers']=sorted(s['writers'])
    active=[a for a,s in evidence.items() if len(s['writers'])>=3 and s['fixed']>=2 and s['harmed']==0]
    return active,evidence


def adaptive(clf,text,active):
    old=outcome(clf,text)[2]
    for a in active:
        edit=candidate(text,a)
        if edit!=text and abs(old)<=.1 and abs(outcome(clf,edit)[2]-old)<=.06:
            return edit,a
    return text,None


def robust(train,seed,penalty,variants,reviewed=()):
    base=model('text',seed).fit([r['original'] for r in train],[r['label'] for r in train])
    tf=base.steps[0][1]
    source=[r['original'] for r in train]
    pairs=[(i,candidate(s,a)) for i,s in enumerate(source) for a in variants if candidate(s,a)!=s]
    pairs.extend((i,r["few"]) for i,r in enumerate(train) if r["id"] in reviewed and r["few"]!=r["original"])
    # Weight each source equally, including those producing multiple variants.
    count=Counter(i for i,_ in pairs)
    X=tf.transform(source)
    Z=tf.transform([s for _,s in pairs])
    idx=np.array([i for i,_ in pairs],dtype=int)
    subs=np.array([1/count[i] for i in idx])
    D=Z-X[idx]
    y=np.array([r['label']==LABELS[1] for r in train],dtype=float)
    weights=np.array([len(y)/(2*sum(y==t)) for t in y])
    def obj(params):
        w,b=params[:-1],params[-1]
        x=X@w+b
        z=Z@w+b
        err=weights*(expit(x)-y)
        errz=subs*weights[idx]*(expit(z)-y[idx])
        delta=D@w
        loss=(np.dot(weights,np.logaddexp(0,x)-y*x)
             +np.dot(subs*weights[idx],np.logaddexp(0,z)-y[idx]*z)
             +.5*(w@w)+penalty*np.dot(subs,delta*delta))/len(y)
        grad=np.r_[X.T@err+Z.T@errz+w+2*penalty*(D.T@(subs*delta)),err.sum()+errz.sum()]/len(y)
        return loss,grad
    lr=base.steps[1][1]
    result=minimize(obj,np.r_[lr.coef_[0],lr.intercept_],jac=True,method='L-BFGS-B',
                    options={'maxiter':250,'gtol':1e-7})
    if not result.success:
        raise RuntimeError(result.message)
    lr.coef_[0],lr.intercept_[0]=result.x[:-1],result.x[-1]
    return base,len(pairs)


def audit_tags(text):
    patterns={'rhetorical_or_question':r'\?', 'attribution_or_quotation':r'"|“|\b(?:said|according to)\b',
              'modal_or_ambiguous':r'\b(?:may|might|perhaps|probably|seems?)\b',
              'negation':r"\bnot\b|n['’]t\b",'sarcasm_candidate':r'\b(?:of course|sure|what a|as if)\b'}
    return [k for k,p in patterns.items() if re.search(p,text,re.I)]


def run(corpus,output):
    c={r['source_id']:r for r in map(json.loads,corpus.read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
    metadata=[r for r in load()[0] if r['split'] in ('train','val')]
    rows=[dict(**r,original=c[r['id']]['source'],few=c[r['id']]['rewrite']) for r in metadata]
    train=[r for r in rows if r['split']=='train']
    dev=[r for r in rows if r['split']=='val']
    assert len(train)==96 and len(dev)==43
    assert not {r['author'] for r in train}&{r['author'] for r in dev}
    rules=tuple(RULES)+('editorial_leadin',)
    active,evidence=choose_policy(train,rules,SEEDS[0])
    review_key=json.loads((OLD/'fs96_review_key.json').read_text())
    with (HERE.parent/'independent_evaluation'/'fs96_blind_decisions.csv').open(encoding='utf-8-sig',newline='') as f:
        reviewed={review_key[r['review_id']] for r in csv.DictReader(f) if r['narrative_verdict']=='Preserved'}
    audit=[]
    seed_scores={}
    for seed in SEEDS:
        frozen=model('text',seed).fit([r['original'] for r in train],[r['label'] for r in train])
        few_model=model('text',seed).fit([r['few'] for r in train],[r['label'] for r in train])
        pair0,n=robust(train,seed,0.,rules)
        pair1,_=robust(train,seed,2.,rules)
        broad0,n_broad=robust(train,seed,0.,rules,reviewed)
        broad1,_=robust(train,seed,2.,rules,reviewed)
        scenarios={'Original':(frozen,'original'),'Original/FewShot':(frozen,'few'),
                   'FewShot/Original':(few_model,'original'),'FewShot/FewShot':(few_model,'few'),
                   'Adaptive':(frozen,'edited'),'Paired':(pair0,'original'),'Consistency':(pair1,'original'),
                   'ReviewedPairs':(broad0,'original'),'ReviewedConsistency':(broad1,'original')}
        for r in dev:
            r['edited'],r['chosen']=adaptive(frozen,r['original'],active)
        predictions={}
        for name,(clf,k) in scenarios.items():
            predictions[name]=[dict(id=r['id'],author=r['author'],truth=r['label'],prediction=outcome(clf,r[k])[0],
                                    p_right=outcome(clf,r[k])[1]) for r in dev]
        seed_scores[seed]={a:classification(p) for a,p in predictions.items()}
        if seed==SEEDS[0]:
            baseline=predictions['Original']
            cases={}
            for a,p in predictions.items():
                cases[a]=dict(fixed=sum(x['truth']!=x['prediction'] and y['truth']==y['prediction'] for x,y in zip(baseline,p)),
                    harmed=sum(x['truth']==x['prediction'] and y['truth']!=y['prediction'] for x,y in zip(baseline,p)))
            for r,p in zip(dev,baseline):
                attempts={}
                for a in rules:
                    edit=candidate(r['original'],a)
                    if edit!=r['original']:
                        pred,prob,_=outcome(frozen,edit)
                        attempts[a]=dict(prediction=pred,p_right=prob,delta_p_right=prob-p['p_right'])
                audit.append(dict(**p,few_prediction=outcome(frozen,r['few'])[0],few_p_right=outcome(frozen,r['few'])[1],
                    tags=audit_tags(r['original']),original=explain(frozen,r['original']),few=explain(frozen,r['few']),
                    interventions=attempts))
    output.mkdir(parents=True,exist_ok=True)
    (output/'private_development_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    aggregates=dict(selected_rules=active,train_evidence=evidence,seed_scores=seed_scores,pairs=n,reviewed_pairs=n_broad,reviewed_sources=len(reviewed),transitions=cases,
        cases_audited=len(audit),baseline_errors=sum(x['truth']!=x['prediction'] for x in audit),
        baseline_errors_by_tag=dict(Counter(t for x in audit if x['truth']!=x['prediction'] for t in x['tags'])),
        baseline_correct_by_tag=dict(Counter(t for x in audit if x['truth']==x['prediction'] for t in x['tags'])),
        largest_occlusion_abs_logit=max((abs(z['delta_logit']) for r in audit for z in r['original']['sentence_occlusion']),default=0))
    (HERE/'deep_aggregate.json').write_text(json.dumps(aggregates,indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--corpus',type=Path,default=OLD/'fs209_results'/'corpus.jsonl')
    parser.add_argument('--out',type=Path,default=HERE/'local'/'deep')
    args=parser.parse_args()
    run(args.corpus,args.out)
