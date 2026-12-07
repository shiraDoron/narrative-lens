"""Measure whether content-bearing words alone retain an author signal."""
import json
import re

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from repair import HERE, load_repaired
from run import SEEDS, StratifiedGroupKFold, measures, model

WORD=re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def run():
    rows,_=load_repaired()
    train=[r for r in rows if r['split']=='train']
    authors=[r['author'] for r in train]
    groups=[r['group'] for r in train]
    names=sorted(set(authors))
    conditions={}
    for name, keep in [('ContentWords',False),('FunctionWords',True)]:
        data=[]
        for r in train:
            text=' '.join(v for v in r['slots'].values() if v)
            tokens=[w.lower() for w in WORD.findall(text)]
            data.append(' '.join(w for w in tokens if (w in ENGLISH_STOP_WORDS)==keep) or 'empty')
        conditions[name]=data
    result={}
    for name, data in conditions.items():
        for seed in SEEDS:
            folds=StratifiedGroupKFold(5,shuffle=True,random_state=seed)
            actual=[]
            predicted=[]
            for fit,test in folds.split(data,authors,groups):
                assert not {groups[i] for i in fit}&{groups[i] for i in test}
                clf=model('text',seed).set_params(logisticregression__solver='lbfgs')
                clf.fit([data[i] for i in fit],[authors[i] for i in fit])
                predicted.extend(clf.predict([data[i] for i in test]))
                actual.extend(authors[i] for i in test)
            result.setdefault(name,[]).append(dict(seed=seed,**measures(actual,predicted,names)))
    with (HERE/'field_author.json').open('w',encoding='utf-8') as f:
        json.dump(result,f,indent=2)


if __name__=='__main__':
    run()
