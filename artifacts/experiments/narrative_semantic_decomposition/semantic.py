"""A label-free clause/evidence representation with author-held-out ablations."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import OLD,SEEDS,load,model
from sklearn.metrics import accuracy_score,f1_score

from semantic_decomposition import GROUPS, representation, serialize


def scores(y,p):
    return dict(macro_f1=float(f1_score(y,p,average='macro',labels=['Left-wing','Right-wing'],zero_division=0)),
                accuracy=float(accuracy_score(y,p)),n=len(y))


def run(corpus):
    import spacy,torch
    torch.set_num_threads(2)
    nlp=spacy.load('en_core_web_trf',exclude=['ner'])
    rows=[r for r in load()[0] if r['split'] in ('train','val')]
    source={r['source_id']:r for r in map(json.loads,corpus.read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
    texts={}
    for r in rows:
        c=source[r['id']]
        assert r['text']['Original']==c['source']
        r['text']['FewShot']=c['rewrite']
        texts[c['source']]=None
        texts[c['rewrite']]=None
    destination=HERE/'local'/'representations.jsonl'
    reps={}
    if destination.exists():
        for line in destination.read_text(encoding='utf-8').splitlines():
            row=json.loads(line)
            reps[row['text']]=row['representation']
    pending=[t for t in texts if t not in reps]
    with destination.open('a',encoding='utf-8') as sink:
        for t,doc in zip(pending,nlp.pipe(pending,batch_size=8)):
            reps[t]=representation(t,doc)
            sink.write(json.dumps(dict(text=t,representation=reps[t]),ensure_ascii=False)+'\n')
    train=[r for r in rows if r['split']=='train']
    dev=[r for r in rows if r['split']=='val']
    authors=sorted({r['author'] for r in train})
    assert not set(authors)&{r['author'] for r in dev}
    arms={'Original':('Original',False,False),'FewShot':('FewShot',False,False),
          'Semantic':('Original',True,True),'Original+Semantic':('Original',True,False),
          'FewShot+Semantic':('FewShot',True,False)}
    def inputs(rows,arm,omit=None):
        a,use,only=arms[arm]
        vals=[]
        for r in rows:
            text=r['text'][a]
            vals.append((text if not only else '')+(' '+serialize(reps[text],omit) if use else ''))
        return vals
    folds=[([r for r in train if r['author']!=a],[r for r in train if r['author']==a]) for a in authors]
    folds_by_split={'train_loao':folds,'development':[(train,dev)]}
    report={}
    raw={}
    for split,groups in folds_by_split.items():
        report[split]={}
        for arm in arms:
            variants=[None,*GROUPS] if arms[arm][1] else [None]
            for omit in variants:
                records=[]
                for fit,test in groups:
                    clf=model('text',SEEDS[0]).fit(inputs(fit,arm,omit),[r['label'] for r in fit])
                    x=inputs(test,arm,omit)
                    records.extend(dict(id=r['id'],author=r['author'],label=r['label'],pred=str(p),p_right=float(q[1]))
                                   for r,p,q in zip(test,clf.predict(x),clf.predict_proba(x)))
                key=arm if omit is None else f'{arm}-without-{omit}'
                report[split][key]=scores([r['label'] for r in records],[r['pred'] for r in records])
                raw[f'{split}/{key}']=records
    (HERE/'semantic_results.json').write_text(json.dumps(dict(results=report,groups=GROUPS,parser=nlp.meta['version'],
        n_train=len(train),n_dev=len(dev),mean_predicates=sum(len(reps[t]['claims']) for t in texts)/len(texts)),indent=2),encoding='utf-8')
    (HERE/'local'/'semantic_predictions.json').write_text(json.dumps(raw,indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--corpus',type=Path,default=OLD/'fs209_results'/'corpus.jsonl')
    run(parser.parse_args().corpus)
