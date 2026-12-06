"""Fixed-ratio semantic controls and Train-only operating point diagnostics."""
import collections,json,re,sys
from pathlib import Path
from statistics import mean
import numpy as np
from scipy.sparse import hstack
from scipy.special import expit,logit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from sklearn.metrics import roc_auc_score,brier_score_loss,log_loss
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from semantic import OLD,SEEDS,load,scores,serialize,model
from evidence_v2 import build,neutralized,token_roles

ARMS=('FewShot','Single','Separate','SeparateJoint','NoNorm','Shuffled','Duplicate','RandomEmphasis','RandomMask','Lead','Neutralized','RoleChannels','ContextWeight','RandomRoleWeight','Original+Few+Semantic')
TOKEN=re.compile(r'\b\w\w+\b')
SENT=re.compile(r'(?<=[.!?])\s+')


def role_text(text,mask,quoted):
    spans=[q for s in mask['sentences'] for q in s['quote_spans']]
    if quoted:
        return ' '.join(text[a:b] for a,b in spans) or 'no_quote'
    out=[]
    cursor=0
    for a,b in spans:
        out.append(text[cursor:a])
        cursor=b
    return ' '.join(out+[text[cursor:]]) or 'no_narrator_material'


def prepare(rows,reps,seed=1206):
    rng=np.random.default_rng(seed)
    for r in rows:
        r['sem']=serialize(reps[r['few']])
        r['mask']=build(r['id'],r['few'])
    # Deterministic length-preserving permutation of semantic documents independent of label.
    donors=rng.permutation(len(rows))
    for i,r in enumerate(rows):
        text=r['few']
        words=TOKEN.findall(text)
        n=len(r['sem'].split())
        donor=rows[donors[i]]['sem'].split()
        draw=lambda t,count:' '.join(rng.choice(t,size=count,replace=True).tolist()) if t and count else ''
        r['FewShot']=text
        r['Single']=text+' '+r['sem']
        r['NoNorm']=r['Single']
        r['Shuffled']=text+' '+(' '.join(donor[j%len(donor)] for j in range(n)))
        r['Duplicate']=text+' '+(' '.join(words[j%len(words)] for j in range(n)) if words else '')
        r['RandomEmphasis']=text+' '+draw(words,n)
        # Match safe-edit length on the rows that would actually be edited.
        edit=neutralized(text,r['mask'])
        budget=max(0,len(TOKEN.findall(text))-len(TOKEN.findall(edit)))
        keep=np.ones(len(words),dtype=bool)
        if budget:
            keep[rng.choice(len(words),size=min(budget,len(words)),replace=False)]=False
        r['RandomMask']=' '.join(w for j,w in enumerate(words) if keep[j]) if budget else text
        s=SENT.split(text)
        r['Lead']=' '.join(s[:-1]) if len(s)>1 else text
        r['Neutralized']=edit
        r['narrator']=role_text(text,r['mask'],False)
        r['quoted']=role_text(text,r['mask'],True)
        q=sum(t['role']=='quoted_protected' for t in token_roles(text,r['mask']))
        positions=set(rng.choice(len(words),size=min(q,len(words)),replace=False).tolist()) if q and words else set()
        r['random_quote']=' '.join(w for j,w in enumerate(words) if j in positions) or 'no_quote'
        r['random_narrator']=' '.join(w for j,w in enumerate(words) if j not in positions) or 'no_narrator_material'


def fit_arm(fit,test,arm):
    y=[r['label'] for r in fit]
    if arm in ('Separate','SeparateJoint','RoleChannels','ContextWeight','RandomRoleWeight','Original+Few+Semantic'):
        channels={'Separate':[('few',1),('sem',1)],
                  'SeparateJoint':[('few',1),('sem',1)],
                  'RoleChannels':[('narrator',1),('quoted',1),('sem',1)],
                  'ContextWeight':[('narrator',1),('quoted',.35),('sem',1)],
                  'RandomRoleWeight':[('random_narrator',1),('random_quote',.35),('sem',1)],
                  'Original+Few+Semantic':[('original',1),('few',1),('sem',1)]}[arm]
        arrays=[[],[]]
        for key,weight in channels:
            tf=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,norm=None if arm=='SeparateJoint' else 'l2').fit([r[key] for r in fit])
            for slot,rows in enumerate((fit,test)):
                arrays[slot].append(tf.transform([r[key] for r in rows])*weight)
        clf=LogisticRegression(class_weight='balanced',solver='liblinear',random_state=7,max_iter=2000)
        packed=[hstack(parts,format='csr') for parts in arrays]
        if arm=='SeparateJoint':
            packed=[normalize(x) for x in packed]
        clf.fit(packed[0],y)
        return clf.predict_proba(packed[1])[:,1],packed[0].shape[1]
    m=model('text',SEEDS[0])
    if arm=='NoNorm':
        m.set_params(tfidfvectorizer__norm=None)
    m.fit([r[arm] for r in fit],y)
    return m.predict_proba([r[arm] for r in test])[:,1],len(m[0].vocabulary_)


def measures(rows,p,threshold=.5):
    y=[r['label'] for r in rows]
    pred=np.where(p>=threshold,'Right-wing','Left-wing')
    return dict(**scores(y,pred),auc=roc_auc_score(y,p),brier=brier_score_loss(np.array(y)=='Right-wing',p),
                logloss=log_loss(y,p,labels=['Left-wing','Right-wing']))


def run():
    corpus={r['source_id']:r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
    reps={r['text']:r['representation'] for r in map(json.loads,(HERE.parent/'local'/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
    rows=[dict(**r,original=corpus[r['id']]['source'],few=corpus[r['id']]['rewrite'])
          for r in load()[0] if r['split'] in ('train','val')]
    train=[r for r in rows if r['split']=='train']
    dev=[r for r in rows if r['split']=='val']
    assert not {r['author'] for r in train}&{r['author'] for r in dev}
    # Fit placebo permutation independently inside each author-disjoint partition.
    prepare(train,reps)
    prepare(dev,reps)
    folds=[([r for r in train if r['author']!=a],[r for r in train if r['author']==a])
           for a in sorted({r['author'] for r in train})]
    pooled=[r for _,test in folds for r in test]
    result={}
    pp={}
    for arm in ARMS:
        oof=[]
        for fit,test in folds:
            # No semantic donor crosses into a held-author fold.
            fit=[dict(r) for r in fit]; test=[dict(r) for r in test]
            prepare(fit,reps);prepare(test,reps)
            oof.extend(fit_arm(fit,test,arm)[0])
        oof=np.array(oof)
        p,vocab=fit_arm(train,dev,arm)
        pp[arm]=p
        threshold=max(np.arange(.40,.601,.005),key=lambda t:(measures(pooled,oof,t)['macro_f1'],-abs(t-.5)))
        # Monotone Platt calibration; do not reverse the score when LOAO correlation is negative.
        y=[r['label'] for r in pooled]
        logit_input=lambda z:logit(np.clip(z,1e-6,1-1e-6)).reshape(-1,1)
        cal=LogisticRegression().fit(logit_input(oof),y)
        calibrated=cal.predict_proba(logit_input(p))[:,1] if cal.coef_[0,0]>0 else p
        result[arm]=dict(train=measures(pooled,oof),development=measures(dev,p),
                         threshold=float(threshold),threshold_development=measures(dev,p,threshold),
                         calibrated_development=measures(dev,calibrated),platt_slope=float(cal.coef_[0,0]),vocabulary=vocab)
    base=pp['FewShot']; new=pp['Single']
    cases=[]
    for r,a,b in zip(dev,base,new):
        y=r['label']=='Right-wing'
        first=(a>=.5)==y
        second=(b>=.5)==y
        cases.append(dict(id=r['id'],author=r['author'],label=r['label'],few=float(a),semantic=float(b),
            outcome='fixed' if second and not first else 'harmed' if first and not second else 'stable'))
    placebo_repeats={a:[] for a in ('RandomEmphasis','Shuffled','RandomRoleWeight')}
    for seed in range(1206,1226):
        a=[dict(r) for r in train]; b=[dict(r) for r in dev]
        prepare(a,reps,seed);prepare(b,reps,seed)
        for arm in placebo_repeats:
            placebo_repeats[arm].append(measures(b,fit_arm(a,b,arm)[0])['macro_f1'])
    body=dict(metrics=result,placebo_development=placebo_repeats,intervention=dict(safe_edits=sum(not r['mask']['abstain'] for r in rows),
               quoted=sum(any(s['quote_spans'] for s in r['mask']['sentences']) for r in rows)),
               transitions={state:dict(n=sum(r['outcome']==state for r in cases),
                   by_author=collections.Counter(r['author'] for r in cases if r['outcome']==state),
                   by_label=collections.Counter(r['label'] for r in cases if r['outcome']==state),
                   within_002=sum(r['outcome']==state and abs(r['few']-.5)<=.02 for r in cases))
                   for state in ('fixed','harmed')},
               length={a:mean(len(r[a].split()) for r in dev) for a in ('FewShot','Single','Shuffled','Duplicate','RandomEmphasis','Lead')})
    (HERE/'results.json').write_text(json.dumps(body,indent=2),encoding='utf-8')
    (HERE/'local'/'gain_cases.json').write_text(json.dumps(cases,indent=2),encoding='utf-8')
    (HERE/'local'/'masks.jsonl').write_text(''.join(json.dumps(dict(**r['mask'],tokens=token_roles(r['few'],r['mask'])))+'\n' for r in rows),encoding='utf-8')


if __name__=='__main__':
    run()
