"""Four-arm paired Train LOAO and fixed three-arm official evaluation."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
from importlib.metadata import version
from itertools import combinations
import json
from pathlib import Path
import random
import sys

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'src'),str(EXP/'minimal_followup_20261117')]
from narrative_lens.data.text_dedup import get_shingles,jaccard,NEAR_DUP_THRESHOLD
from style_analysis import load_features

OLD=EXP/'style_intervention_v2_20261026'
EXT=EXP/'data_completion_20261109/runs/extension_v1_run01'
STYLE=EXT/'candidate_105/CANDIDATE_ID_MAP_105.csv'
STYLE_OLD=EXP/'chatgpt_style_rewrite_30_20261102/rewrite_validation.csv'
STYLE_NEW=EXT/'automatic_qc/rewrite_validation.csv'
QUARANTINE=EXP/'train_collection_v2_20261117/QUARANTINED_SOURCES.csv'
SEEDS=(7,42,123,2026,31415)
ARMS=('Original','Paraphrase','Style','Uniform')
SCOPE=('guard_negation','guard_certainty','guard_attribution','guard_framing_anchors',
       'guard_future_tense','guard_quotations')
LABELS=('Left-wing','Right-wing')


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    paths=[OLD/'analysis_cohort.csv',OLD/'generated_rewrites.jsonl',OLD/'rewrite_validation.csv',
           STYLE,STYLE_OLD,STYLE_NEW,QUARANTINE]
    cohort=read(paths[0])
    assert len(cohort)==len({r['row_id'] for r in cohort})==218
    author_sets={split:{r['author'] for r in cohort if r['split']==split}
                 for split in ('train','val','test')}
    assert tuple(map(len,author_sets.values()))==(9,4,6)
    assert not any(a&b for a,b in combinations(author_sets.values(),2))
    raw=[json.loads(line) for line in paths[1].read_text(encoding='utf-8').splitlines()]
    variants={(r['row_id'],r['condition']):r for r in raw}
    guards={(r['row_id'],r['condition']):r for r in read(paths[2])}
    styles={r['ID']:r for r in read(STYLE)}
    style_qc={r['row_id']:r for p in (STYLE_OLD,STYLE_NEW) for r in read(p)}
    assert set(styles)==set(style_qc)=={r['row_id'] for r in cohort if r['split']=='train'}
    blocked={r['source_url'] for r in read(QUARANTINE)}
    excluded={}
    items=[]
    for r in cohort:
        rid=r['row_id']
        text={'Original':r['text']}
        qc={}
        for arm,condition in [('Paraphrase','Paraphrase'),('Uniform','Normalized')]:
            variant=variants[rid,condition]
            assert variant['original']==r['text']
            text[arm]=variant['rewrite']
            qc[arm]=guards[rid,condition]
        if rid in styles:
            assert styles[rid]['Original']==r['text']
            text['Style']=styles[rid]['Style']
            qc['Style']=style_qc[rid]
        if r['source_url'] in blocked:
            excluded[rid]='existing source quarantine'
        items.append(dict(id=rid,group=r['source_url'],author=r['author'],split=r['split'],
                          label=r['narrative_name'],text=text,qc=qc))
    residual=[r for r in items if r['id'] not in excluded]
    shingles=[[get_shingles(t) for t in r['text'].values()] for r in residual]
    collisions=[]
    for i,j in combinations(range(len(residual)),2):
        a,b=residual[i],residual[j]
        if (a['group']==b['group'] or set(a['text'].values())&set(b['text'].values()) or
                any(jaccard(x,y)>=NEAR_DUP_THRESHOLD for x in shingles[i] for y in shingles[j])):
            collisions.append([a['id'],b['id']])
            excluded[a['id']]=excluded[b['id']]='cross-source exact or lexical variant collision'
    cleaned=[r for r in items if r['id'] not in excluded]
    assert len({r['group'] for r in cleaned})==len(cleaned)
    return cleaned,dict(input_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in paths},
                        original_counts=dict(Counter(r['split'] for r in items)),
                        clean_counts=dict(Counter(r['split'] for r in cleaned)),
                        excluded=excluded,collisions=collisions)


def measures(y,p,labels):
    precision,recall,f1,support=precision_recall_fscore_support(y,p,labels=labels,zero_division=0)
    return dict(accuracy=accuracy_score(y,p),macro_f1=float(np.mean(f1)),labels=list(labels),
                precision=precision.tolist(),recall=recall.tolist(),support=support.tolist(),
                confusion=confusion_matrix(y,p,labels=labels).tolist())


def model(kind,seed):
    head=LogisticRegression(C=1,max_iter=2000,random_state=seed,class_weight='balanced',solver='liblinear' if kind=='text' else 'lbfgs')
    if kind=='style':
        return make_pipeline(StandardScaler(),head)
    if kind=='embedding':
        return head
    return make_pipeline(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,min_df=1),head)


def features(r,arm,kind,surface):
    return surface[r['id'],arm] if kind in ('style','embedding') else r['text'][arm]


def matrix(folds,arms,surface,kind):
    traces=[]
    for seed in SEEDS:
        for fit, assess in folds:
            assert not {r['author'] for r in fit}&{r['author'] for r in assess}
            if not fit or not assess or len({r['label'] for r in fit})!=2:
                raise ValueError('An author-held-out fold is not estimable')
            y=[r['label'] for r in fit]
            ids=[r['id'] for r in assess]
            for train in (*arms,'Majority'):
                dummy=train=='Majority'
                m=DummyClassifier(strategy='most_frequent') if dummy else model(kind,seed)
                m.fit(np.zeros((len(fit),1)) if dummy else [features(r,train,kind,surface) for r in fit],y)
                for test in arms:
                    pred=m.predict(np.zeros((len(assess),1)) if dummy else
                                   [features(r,test,kind,surface) for r in assess])
                    traces.extend(dict(seed=seed,train=train,test=test,id=i,author=r['author'],
                                       actual=r['label'],predicted=str(p)) for i,r,p in zip(ids,assess,pred))
    summary={}
    for a in (*arms,'Majority'):
        for b in arms:
            by_seed=[]
            for seed in SEEDS:
                rows=[r for r in traces if (r['train'],r['test'],r['seed'])==(a,b,seed)]
                assert len({r['id'] for r in rows})==len(rows)
                by_seed.append(dict(seed=seed,**measures([r['actual'] for r in rows],
                                                           [r['predicted'] for r in rows],LABELS)))
            summary[a+'/'+b]=dict(n=len(rows),by_seed=by_seed,**{
              key+'_mean':float(np.mean([s[key] for s in by_seed])) for key in ('accuracy','macro_f1')},
              macro_f1_sd=float(np.std([s['macro_f1'] for s in by_seed],ddof=1)))
    return dict(metrics=summary,predictions=traces,
                paired_cluster_ci=intervals(traces,[a for a in arms if a!='Original']))


def intervals(traces,arms):
    indexes={a:i for i,a in enumerate(sorted({r['author'] for r in traces}))}
    counts=np.zeros((len(indexes),len(SEEDS),1+3*len(arms),2,2),dtype=np.int32)
    conditions=[('Original','Original')]+[(a,b) for arm in arms for a,b in
        [(arm,'Original'),('Original',arm),(arm,arm)]]
    keyed={pair:i for i,pair in enumerate(conditions)}
    for r in traces:
        k=keyed.get((r['train'],r['test']))
        if k is not None:
            counts[indexes[r['author']],SEEDS.index(r['seed']),k,
                   LABELS.index(r['actual']),LABELS.index(r['predicted'])]+=1
    weights=np.random.default_rng(20261130).multinomial(
        len(indexes),np.full(len(indexes),1/len(indexes)),size=2000)
    pooled=np.einsum('da,askij->dskij',weights,counts)
    denom=pooled.sum(-1)+pooled.sum(-2)
    tp=np.diagonal(pooled,axis1=-2,axis2=-1)
    f1=np.divide(2*tp,denom,out=np.zeros_like(denom,dtype=float),where=denom>0).mean(axis=(1,3))
    return {'/'.join(pair):np.quantile(f1[:,k]-f1[:,0],[.025,.975]).tolist()
            for k,pair in enumerate(conditions) if k}


def author_probe(items, surface):
    authors=sorted({r['author'] for r in items})
    counts=Counter(r['author'] for r in items)
    folds=min(min(counts.values()),5)
    if folds<2:
        return dict(unavailable='Some authors have only one eligible article')
    scores={}
    for seed in SEEDS:
        split=StratifiedGroupKFold(n_splits=folds,shuffle=True,random_state=seed)
        labels=[r['author'] for r in items]
        groups=[r['group'] for r in items]
        for name in ('Original','Uniform'):
            for target in ('Original','Uniform'):
                pairs=[]
                for fit,assess in split.split(items,labels,groups):
                    assert not {groups[i] for i in fit}&{groups[i] for i in assess}
                    if {labels[i] for i in fit}!=set(authors):
                        return dict(unavailable='Balanced article partition excludes an author from fitting')
                    m=model('style',seed)
                    m.fit([surface[items[i]['id'],name] for i in fit],[labels[i] for i in fit])
                    predictions=m.predict([surface[items[i]['id'],target] for i in assess])
                    pairs.extend((labels[i],p) for i,p in zip(assess,predictions))
                scores.setdefault(name+'/'+target,[]).append(dict(seed=seed,
                      **measures([a for a,_ in pairs],[b for _,b in pairs],authors)))
    majority=max(counts,key=counts.get)
    return dict(n=len(items),folds=folds,author_counts=dict(counts),
                majority_reference=measures(labels,[majority]*len(items),authors),metrics=scores)


def convergence(items,surface):
    base=np.array([surface[r['id'],'Original'] for r in items])
    mu,sd=base.mean(0),base.std(0)
    sd[sd==0]=1
    out={}
    for arm in ARMS:
        x=(np.array([surface[r['id'],arm] for r in items])-mu)/sd
        authors=sorted({r['author'] for r in items})
        groups=[x[[r['author']==a for r in items]] for a in authors]
        centers=np.array([g.mean(0) for g in groups])
        out[arm]=dict(between_author=float(np.mean(np.var(centers,axis=0))),
                      within_author=float(np.mean([np.var(g,axis=0).mean() for g in groups])),
                      total=float(np.var(x,axis=0).mean()),
                      raw_feature_means=np.mean(x*sd+mu,axis=0).tolist(),
                      raw_feature_std=np.std(x*sd+mu,axis=0).tolist())
    return out


def review_packet(train,out):
    pairs=[dict(review_id=f'UR{i:04}',original=r['text']['Original'],rewrite=r['text'][arm],
                claim='',stance='',framing='',values='',responsibility='',legitimacy='',emphasis='',
                style='',evidence='',reviewer='') for i,(r,arm) in enumerate(
                    [(r,arm) for r in train for arm in ARMS[1:]],1)]
    key=[dict(review_id=p['review_id'],source_id=r['id'],arm=arm) for p,(r,arm) in zip(
        pairs,[(r,a) for r in train for a in ARMS[1:]])]
    for role,seed in [('A',732),('B',733)]:
        order=pairs.copy()
        random.Random(seed).shuffle(order)
        with (out/f'REVIEW_{role}.csv').open('x',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(pairs[0]))
            writer.writeheader()
            writer.writerows(order)
    (out/'COORDINATOR_KEY.json').write_text(json.dumps(key,indent=2)+'\n',encoding='utf-8')


def run(out):
    items,audit=load()
    print('Clean cohort',audit['clean_counts'],flush=True)
    feat,paths=load_features()
    audit['feature_code_sha256']={p.name:sha(p) for p in paths}
    surface={(r['id'],a):feat(t) for r in items for a,t in r['text'].items()}
    train=[r for r in items if r['split']=='train']
    official_arms=('Original','Paraphrase','Uniform')
    cohorts={}
    for name,arms,matching in [('all',ARMS,False),('matched',ARMS,True)]:
        subset=[r for r in train if not matching or all(r['qc'][a]['passed']=='True' for a in arms[1:])]
        authors=sorted({r['author'] for r in subset})
        folds=[([r for r in subset if r['author']!=a],[r for r in subset if r['author']==a]) for a in authors]
        counts=dict(Counter(r['label'] for r in subset))
        row=dict(n=len(subset),authors=len(authors),label_counts=counts)
        if len(authors)>=2 and all(len({r['label'] for r in fit})==2 for fit,_ in folds):
            row.update(text=matrix(folds,arms,surface,'text'),style=matrix(folds,arms,surface,'style'),
                       author=author_probe(subset,surface),convergence=convergence(subset,surface))
        cohorts[name]=row
        print('Train',name,len(subset),flush=True)
    official={}
    for matched in (False,True):
        scope=[r for r in items if not matched or all(r['qc'][a]['passed']=='True' for a in official_arms[1:])]
        fit=[r for r in scope if r['split']=='train']
        entry=dict(n_train=len(fit),assess={})
        for split in ('val','test'):
            assessment=[r for r in scope if r['split']==split]
            row=dict(n=len(assessment),authors=len({r['author'] for r in assessment}))
            if assessment and len({r['label'] for r in fit})==2:
                row['text']=matrix([(fit,assessment)],official_arms,surface,'text')
                row['style']=matrix([(fit,assessment)],official_arms,surface,'style')
            entry['assess'][split]=row
        official['matched' if matched else 'all']=entry
    qc={}
    for scope,source in [('train',train),('val',[r for r in items if r['split']=='val']),
                         ('test',[r for r in items if r['split']=='test'])]:
        qc[scope]={}
        for arm in ARMS[1:]:
            flags=[r['qc'][arm] for r in source if arm in r['qc']]
            if flags:
                qc[scope][arm]=dict(n=len(flags),full=sum(f['passed']=='True' for f in flags),
                    narrative=sum(all(f[k]=='True' for k in SCOPE) for f in flags),
                    nli=sum(f['guard_bidirectional_nli']=='True' for f in flags),
                    reasons=dict(Counter(k for f in flags for k in f['rejection_reasons'].split('|') if k)))
    out.mkdir(parents=True,exist_ok=False)
    review_packet(train,out)
    payload=dict(audit=audit,train_loao=cohorts,official=official,
        qc=qc,seeds=SEEDS,labels='historical provisional labels, not human gold',
        cluster_bootstrap='2000 draws; authors, arms and seeds paired; descriptive with few clusters')
    write_results(payload,out)


def write_results(payload,out):
    predictions={}
    for scope,row in payload['train_loao'].items():
        for kind in ('text','style'):
            if kind in row and 'predictions' in row[kind]:
                predictions[f'train_loao/{scope}/{kind}']=row[kind].pop('predictions')
    for scope,entry in payload['official'].items():
        for split,row in entry['assess'].items():
            for kind in ('text','style'):
                if kind in row and 'predictions' in row[kind]:
                    predictions[f'official/{scope}/{split}/{kind}']=row[kind].pop('predictions')
    content=json.dumps(predictions,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    (out/'predictions.json.gz').write_bytes(gzip.compress(content,mtime=0))
    payload['predictions_file']='predictions.json.gz'
    payload['predictions_sha256']=sha(out/'predictions.json.gz')
    payload['software']={p:version(p) for p in ('numpy','scikit-learn')}
    (out/'results.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    run(parser.parse_args().output)
