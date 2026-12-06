"""Matched, label-free surface interventions on Train LOAO and historical Development."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
from contractions import expand, valid
from sklearn.metrics import accuracy_score, f1_score

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'fixed_template_repair_20261130'
sys.path.insert(0, str(OLD))
sys.path.insert(0, str(HERE.parent / 'uniform_style_20261130'))
from repair import load
from run import model, load_features, SEEDS, StratifiedGroupKFold

DATELINE = re.compile(r"^(?:WASHINGTON|SAN DIEGO|PITTSBURGH)\s+[—–]\s+")
TYPO = str.maketrans({'“':'"','”':'"','’':"'",'‘':"'"})
TOKENS = re.compile(r"\w+|[^\w\s]")
RULES = {
    'negation_contractions': expand,
    'whitespace': lambda text: ' '.join(text.split()),
    'quote_typography': lambda text: text.translate(TYPO),
    'dateline': lambda text: DATELINE.sub('', text, count=1),
}


def guard(original, candidate, rule):
    """Independent acceptance rule: only the permitted structural difference."""
    if not candidate.strip() or original == candidate:
        return False
    if rule == 'negation_contractions':
        return valid(original,candidate)
    if rule == 'dateline':
        prefix = DATELINE.match(original)
        return bool(prefix and candidate == original[prefix.end():])
    if rule == 'quote_typography':
        return (original.translate(TYPO) == candidate.translate(TYPO)
                and TOKENS.findall(original.translate(TYPO)) == TOKENS.findall(candidate))
    if rule == 'whitespace':
        # Keep paragraph boundaries and line breaks inside dialogue or lists.
        return '\n' not in original and '\r' not in original and TOKENS.findall(original) == TOKENS.findall(candidate)
    raise ValueError(rule)


def neutralize(source, rules):
    text = source
    provenance = []
    for rule in rules:
        candidate = RULES[rule](text)
        if guard(text, candidate, rule):
            provenance.append(rule)
            text = candidate
    return text, provenance


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classification(records):
    y = [r['truth'] for r in records]
    p = [r['prediction'] for r in records]
    return dict(n=len(y),macro_f1=float(f1_score(y,p,average='macro',labels=['Left-wing','Right-wing'])),
                accuracy=float(accuracy_score(y,p)))


def transitions(records, baseline):
    base={r['id']:r for r in baseline}
    c=Counter()
    changes=[]
    for r in records:
        old=base[r['id']]
        b=old['prediction']==r['truth']
        a=r['prediction']==r['truth']
        c['corrected' if a and not b else 'harmed' if b and not a else 'stable_correct' if a else 'stable_error']+=1
        if old['prediction']!=r['prediction'] or abs(r['p_right']-old['p_right'])>=.01:
            changes.append(dict(id=r['id'],author=r['author'],rules=r['rules'],
                old=old['prediction'],new=r['prediction'],truth=r['truth'],
                delta_p_right=round(r['p_right']-old['p_right'],6)))
    deltas=[abs(r['p_right']-base[r['id']]['p_right']) for r in records if r['changed']]
    return dict(counts=dict(c),changed_texts=sum(r['changed'] for r in records),
                mean_abs_delta_on_edited=float(np.mean(deltas)) if deltas else None, cases=changes)


def run(output, corpus_path):
    # load() supplies historical split membership, labels and source hashes. Test has no inference.
    rows,audit=load()
    rows=[r for r in rows if r['split'] in ('train','val')]
    corpus={r['source_id']:r for r in map(json.loads,corpus_path.read_text(encoding='utf-8').splitlines())
            if r['split'] in ('train','val')}
    assert len(rows)==len(corpus)==139
    for r in rows:
        original=r['text']['Original']
        assert original==corpus[r['id']]['source']
        r['text']['FewShot']=corpus[r['id']]['rewrite']
        r['tags']={}
        for rule in RULES:
            r['text'][rule],r['tags'][rule]=neutralize(original,(rule,))
        r['text']['NoiseNeutral'],r['tags']['NoiseNeutral']=neutralize(original,RULES)
    train=[r for r in rows if r['split']=='train']
    val=[r for r in rows if r['split']=='val']
    authors=sorted({r['author'] for r in train})
    assert not set(authors)&{r['author'] for r in val}
    folds={'train_loao':[([r for r in train if r['author']!=a],[r for r in train if r['author']==a])
                         for a in authors], 'development':[(train,val)]}
    output_data={}
    arms=('Original','FewShot',*RULES,'NoiseNeutral')
    for name,groups in folds.items():
        series={a:[] for a in arms}
        for fit,test in groups:
            y=[r['label'] for r in fit]
            clf=model('text',SEEDS[0]).fit([r['text']['Original'] for r in fit],y)
            idx=list(clf.classes_).index('Right-wing')
            for a in arms:
                x=[r['text'][a] for r in test]
                p=clf.predict_proba(x)
                series[a].extend(dict(id=r['id'],author=r['author'],truth=r['label'],
                    prediction=str(clf.classes_[np.argmax(prob)]),p_right=float(prob[idx]),
                    changed=t!=r['text']['Original'],rules=r['tags'].get(a,[]))
                    for r,t,prob in zip(test,x,p))
        output_data[name]={a:dict(**classification(series[a]),
            **transitions(series[a],series['Original']),
            by_author={author:classification([r for r in series[a] if r['author']==author])
                       for author in sorted({r['author'] for r in series[a]})},
            by_narrative={label:dict(n=len(g),recall=sum(r['truth']==r['prediction'] for r in g)/len(g))
                          for label in ('Left-wing','Right-wing') if (g:=[r for r in series[a] if r['truth']==label])})
            for a in arms}
        (output/f'{name}_predictions.json').write_text(json.dumps(series,indent=2),encoding='utf-8')
    feature,_=load_features()
    author_probe={a:[] for a in arms}
    labels=[r['author'] for r in train]
    groups=[r['group'] for r in train]
    for seed in SEEDS:
        fold=StratifiedGroupKFold(5,shuffle=True,random_state=seed)
        for a in arms:
            x=np.array([feature(r['text'][a]) for r in train])
            p=np.empty(len(labels),dtype=np.array(labels).dtype)
            for i,j in fold.split(x,labels,groups):
                p[j]=model('style',seed).fit(x[i],np.array(labels)[i]).predict(x[j])
            author_probe[a].append(float(accuracy_score(labels,p)))
    payload=dict(cohort=output_data,author_probe=author_probe,corpus_sha256=digest(corpus_path),inputs=audit,
                 rule_names=list(RULES),seeds=list(SEEDS))
    (output/'results.json').write_text(json.dumps(payload,indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--corpus',type=Path,default=OLD/'fs209_results'/'corpus.jsonl')
    parser.add_argument('--out',type=Path,default=HERE/'local'/'noise')
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    run(args.out,args.corpus)
