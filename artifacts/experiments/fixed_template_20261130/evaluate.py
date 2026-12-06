"""Evaluate extraction, convergence, authorship, and narrative generalization."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import random
import re
import sys

from extract import FIELDS, HERE, MODEL, PROMPT, REV, render

from run import (LABELS, SEEDS, StratifiedGroupKFold, load, load_features, matrix,
                 measures, model, np)
from scipy.spatial.distance import pdist

BASE=('Original','Paraphrase','Style','Uniform')
FIXED=('Soft','Strict','Ultra')
ARMS=BASE+FIXED
OFFICIAL=tuple(a for a in ARMS if a!='Style')


def read_records(path,items):
    records={}
    for line in path.read_text(encoding='utf-8').splitlines():
        row=json.loads(line)
        if row['id'] in records:
            raise ValueError('Repeated extraction source')
        records[row['id']]=row
    for item in items:
        row=records.get(item['id'])
        if row is None:
            continue
        expected=hashlib.sha256(item['text']['Original'].encode()).hexdigest()
        if (row['source_sha256']!=expected or set(row['fields'])!=set(FIELDS)
                or row['templates']!=render(row['fields'])):
            raise ValueError('Extraction binding or renderer mismatch')
        item['text'].update(row['templates'])
        item['slots']=row['fields']
    return records


def author_probe(items,surface):
    labels=[r['author'] for r in items]
    groups=[r['group'] for r in items]
    authors=sorted(set(labels))
    n_splits=min(5,min(Counter(labels).values()))
    if n_splits<2:
        return dict(unavailable='Some authors lack two distinct articles')
    representations={a:[surface[r['id'],a] for r in items] for a in ARMS}
    representations['Fields']=[' '.join(r['slots'][f] or '' for f in FIELDS).strip()
                                or 'unspecified' for r in items]
    representations['Topic']=[r['slots']['topic'] or 'unspecified' for r in items]
    representations['Missing']=[[int(r['slots'][f] is None) for f in FIELDS] for r in items]
    output={}
    conditions=[(a,a) for a in representations]+[('Original',a) for a in ARMS if a!='Original']
    for seed in SEEDS:
        sp=StratifiedGroupKFold(n_splits=n_splits,shuffle=True,random_state=seed)
        splits=list(sp.split(items,labels,groups))
        if any({labels[i] for i in fit}!=set(authors) for fit,_ in splits):
            return dict(unavailable='Invalid article fold for a known author')
        for train,test in conditions:
            pred=[]
            actual=[]
            for fit,assess in splits:
                assert not {groups[i] for i in fit}&{groups[i] for i in assess}
                kind='text' if train in ('Fields','Topic') else 'style'
                m=model(kind,seed)
                if kind=='text':
                    m.set_params(logisticregression__solver='lbfgs')
                m.fit([representations[train][i] for i in fit],[labels[i] for i in fit])
                pred.extend(m.predict([representations[test][i] for i in assess]))
                actual.extend(labels[i] for i in assess)
            output.setdefault(train+'/'+test,[]).append(dict(seed=seed,**measures(actual,pred,authors)))
    return output


def convergence(items,surface):
    original=np.array([surface[r['id'],'Original'] for r in items])
    scale=original.std(0)
    scale[scale==0]=1.
    result={}
    authors=sorted({r['author'] for r in items})
    for arm in ARMS:
        raw=np.array([surface[r['id'],arm] for r in items])
        x=(raw-original.mean(0))/scale
        groups=[x[[r['author']==a for r in items]] for a in authors]
        centroids=np.array([x.mean(0) for x in groups])
        result[arm]=dict(between=float(np.var(centroids,axis=0).mean()),
            within=float(np.mean([np.var(g,axis=0).mean() for g in groups])),
            pair_distance=float(pdist(x,metric='euclidean').mean()/np.sqrt(x.shape[1])),
            sentence_length_mean=float(raw[:,2].mean()),sentence_length_sd=float(raw[:,2].std()),
            sentence_length_within_mean_sd=float(raw[:,11].mean()),
            lexical_diversity=float(raw[:,12].mean()),
            punctuation_dispersion=float(np.var(x[:,4:10],axis=0).mean()),
            function_word_dispersion=float(np.var(x[:,16:],axis=0).mean()))
    return result


def blind(train,out):
    cards=[]
    key={}
    for row in train:
        for a in (*FIXED,'Uniform'):
            rid=f'FT{len(cards)+1:04}'
            cards.append(dict(review_id=rid,original=row['text']['Original'],rewrite=row['text'][a],
                claim='',stance='',framing='',responsibility='',legitimacy='',values='',qualifiers='',
                emphasis='',omissions='',additions='',evidence='',reviewer_id=''))
            key[rid]=dict(source=row['id'],arm=a)
    import csv
    for role,seed in [('A',1130),('B',1131)]:
        order=cards.copy()
        random.Random(seed).shuffle(order)
        with (out/f'REVIEW_{role}.csv').open('x',encoding='utf-8-sig',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(cards[0]))
            writer.writeheader()
            writer.writerows(order)
    (out/'review_key.json').write_text(json.dumps(key,indent=2)+'\n',encoding='utf-8')


def save_matrix(payload,out):
    predictions={}
    def visit(node,path=''):
        if not isinstance(node,dict):
            return
        if 'predictions' in node:
            predictions[path]=node.pop('predictions')
        for key,value in node.items():
            if key not in ('metrics','author','convergence'):
                visit(value,path+'/'+key)
    visit(payload)
    (out/'predictions.json.gz').write_bytes(gzip.compress(
        json.dumps(predictions,separators=(',',':')).encode(),mtime=0))
    (out/'results.json').write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')


def run(extractions,out,qc_path,train_only=False,partial=False):
    items,audit=load()
    records=read_records(extractions,items)
    if train_only:
        items=[r for r in items if r['split']=='train']
        records={r['id']:records[r['id']] for r in items if r['id'] in records}
        if partial:
            items=[r for r in items if r['id'] in records]
    if set(records)!={r['id'] for r in items}:
        raise ValueError('Run evaluation only after all extractions finish')
    train=[r for r in items if r['split']=='train']
    ft_qc=json.loads(qc_path.read_text(encoding='utf-8')) if qc_path else {}
    qc_by_id={r['id']:r for r in ft_qc.get('sources',[])}
    feature,paths=load_features()
    surface={(r['id'],arm):feature(text) for r in items for arm,text in r['text'].items()}
    surface.update({(r['id'],'Missing'):[int(r['slots'][f] is None) for f in FIELDS] for r in items})
    matched=[r for r in train if r['id'] in qc_by_id
             and all(r['qc'][a]['passed']=='True' for a in BASE[1:])
             and all(qc_by_id[r['id']]['arms'][a]['full_pass'] for a in FIXED)]
    cohorts={}
    for name,scope in [('all',train),('shared_qc',matched)]:
        authors=sorted({r['author'] for r in scope})
        folds=[([r for r in scope if r['author']!=a],[r for r in scope if r['author']==a]) for a in authors]
        summary=dict(n=len(scope),authors=len(authors),labels=dict(Counter(r['label'] for r in scope)))
        if len(authors)>=2 and all(len({r['label'] for r in fit})==2 for fit,_ in folds):
            summary.update(text=matrix(folds,ARMS,surface,'text'),
                           style=matrix(folds,ARMS,surface,'style'),
                           missingness=matrix(folds,('Missing',),surface,'style'),
                           author=author_probe(scope,surface),convergence=convergence(scope,surface))
        else:
            summary['reason']='No estimable author-disjoint shared subset under the joint frozen screen'
        cohorts[name]=summary
    official={}
    for name in (() if train_only else ('val','test')):
        scope=[r for r in items if r['split']==name]
        official[name]=dict(n=len(scope),authors=len({r['author'] for r in scope}),
                            text=matrix([(train,scope)],OFFICIAL,surface,'text'),
                            style=matrix([(train,scope)],OFFICIAL,surface,'style'),
                            missingness=matrix([(train,scope)],('Missing',),surface,'style'))
    out.mkdir(parents=True,exist_ok=False)
    blind(train,out)
    summary={split:dict(n=len(subset),codes_complete=sum(r['codes_seen']==13 for r in subset),
                  central_claim_present=sum(bool(r['fields']['claim']) for r in subset),
                  missing_by_field={f:sum(r['fields'][f] is None for r in subset) for f in FIELDS},
                  rejected_copied_sentences=sum(s.startswith('copied_sentence:') for r in subset for s in r['flags']))
             for split in (('train',) if train_only else ('train','val','test'))
             for subset in [[records[r['id']] for r in items if r['split']==split]]}
    provenance=extractions.with_suffix('.manifest.json')
    generator=(json.loads(provenance.read_text(encoding='utf-8')) if provenance.exists()
               else dict(model=MODEL,revision=REV,prompt_sha256=hashlib.sha256(PROMPT.encode()).hexdigest()))
    generator['extraction_sha256']=hashlib.sha256(extractions.read_bytes()).hexdigest()
    save_matrix(dict(audit=audit,extraction=summary,generator=generator,
        seeds=SEEDS,train=cohorts,official=official,
        partial_train_snapshot=partial,
        note='Historical provisional labels; official splits are descriptive reuse. No new independent test.'),
        out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extractions',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--qc',type=Path)
    parser.add_argument('--train-only',action='store_true')
    parser.add_argument('--partial',action='store_true')
    args=parser.parse_args()
    if args.partial and not args.train_only:
        parser.error('--partial requires --train-only')
    run(args.extractions,args.output,args.qc,args.train_only,args.partial)
