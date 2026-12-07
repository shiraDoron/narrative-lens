"""Freeze rewrites and run matched historical holdout classification."""
import csv
import hashlib
import json
from pathlib import Path
import random
import re

from repair import HERE, load
import evaluate as prior
from run import LABELS, SEEDS, load_features, matrix, measures, model, np
from sklearn.dummy import DummyClassifier

OUT=HERE/'fs209_results'
ARMS=('Original','FewShot')
NUM=re.compile(r'\b\d+(?:[.,]\d+)*\b')
KEYS='characters words mean_sentence_words uppercase_fraction question_per100 exclamation_per100 comma_per100 semicolon_per100 colon_per100 newline_per100 mean_word_chars sentence_word_std mattr30 contractions_per100 ellipsis_per100 double_quotes_per100'.split()
FUNCTION_WORDS='a an the and or but because although while if when however therefore also i me my we our you your they their he she it this that these those is are was were be been have has do does of to in on for with from by as at'.split()
NAMES=KEYS+['function_'+w for w in FUNCTION_WORDS]
FAMILIES={'length_lexical':[0,1,2,10,11,12],
          'punctuation_case':[3,4,5,6,7,8,9,13,14,15],
          'function_words':list(range(16,66))}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(rows):
    train=json.loads((HERE/'fs96_results'/'results.json').read_text())
    assert train['n']==96
    old={r['source_id']:r for r in map(json.loads,(HERE/'fs96_rewrites.jsonl').read_text(encoding='utf-8').splitlines())}
    newrows=sorted((r for r in rows if r['split']!='train'),key=lambda r:(r['split']!='val',r['id']))
    with (HERE/'fs209_new.tsv').open(encoding='utf-8-sig',newline='') as f:
        lines=list(csv.reader(f,delimiter='\t'))
    assert [int(k) for k,_ in lines]==list(range(1,114))
    new={r['id']:s for r,(_,s) in zip(newrows,lines)}
    assert set(old)=={r['id'] for r in rows if r['split']=='train'}
    records=[]
    for r in rows:
        source=r['text']['Original']
        if r['id'] in old:
            assert old[r['id']]['original']==source
            rewrite=old[r['id']]['rewrite']
        else:
            rewrite=new[r['id']]
        records.append(dict(source_id=r['id'],split=r['split'],source=source,rewrite=rewrite))
    corpus=OUT/'corpus.jsonl'
    encoded=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records).encode()
    if corpus.exists():
        assert corpus.read_bytes()==encoded,'Frozen corpus differs'
    else:
        corpus.write_bytes(encoded)
    files=[corpus,HERE/'TARGET_FEWSHOT.md',HERE/'FS209_FREEZE.md',HERE/'fs209_new.tsv',HERE/'fs96_rewrites.jsonl']
    hashes={p.name:sha(p) for p in files}
    manifest=OUT/'manifest.json'
    if manifest.exists():
        assert json.loads(manifest.read_text())==hashes
    else:
        manifest.write_text(json.dumps(hashes,indent=2),encoding='utf-8')
    blind=[r for r in records if r['split']!='train']
    random.Random(20261202).shuffle(blind)
    with (OUT/'model2_blind.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(('review_id','source','candidate'))
        w.writerows((f'H{i:03}',r['source'],r['rewrite']) for i,r in enumerate(blind,1))
    (OUT/'review_key.json').write_text(json.dumps({f'H{i:03}':r['source_id']
        for i,r in enumerate(blind,1)},indent=2),encoding='utf-8')
    return {r['source_id']:r for r in records}


def diagnosis(train,splits,vectors):
    y=[r['label'] for r in train]
    out={}
    for arm in ARMS:
        X=np.array([vectors[r['id'],arm] for r in train])
        target=model('style',SEEDS[0]).fit(X,y)
        author=model('style',SEEDS[0]).fit(X,[r['author'] for r in train])
        coef=target[-1].coef_[0]
        authorcoef=np.std(author[-1].coef_,axis=0)
        report=dict(feature_weights=[
            dict(name=name,narrative=float(c),author_variation=float(a))
            for name,c,a in zip(NAMES,coef,authorcoef)])
        report['ablation']={}
        for family,columns in FAMILIES.items():
            for tag,chosen in ((family+'_only',columns),(family+'_removed',[i for i in range(66) if i not in columns])):
                clf=model('style',SEEDS[0]).fit(X[:,chosen],y)
                report['ablation'][tag]={s:measures([r['label'] for r in rows],
                    clf.predict(np.array([vectors[r['id'],arm] for r in rows])[:,chosen]),LABELS)
                    for s,rows in splits.items()}
        out[arm]=report
    return out


def run():
    rows,audit=load()
    assert len(rows)==209
    records=freeze(rows)
    feature,_=load_features()
    for r in rows:
        r['text']['FewShot']=records[r['id']]['rewrite']
    train=[r for r in rows if r['split']=='train']
    splits={s:[r for r in rows if r['split']==s] for s in ('val','test')}
    assert [len(train),*(len(s) for s in splits.values())]==[96,43,70]
    author_sets=[{r['author'] for r in s} for s in (train,*splits.values())]
    assert sum(map(len,author_sets))==len(set.union(*author_sets))
    vectors={(r['id'],a):feature(r['text'][a]) for r in rows for a in ARMS}
    assert all(len(x)==len(NAMES)==66 for x in vectors.values())
    checks={rid:sorted(set(NUM.findall(r['source']))^set(NUM.findall(r['rewrite'])))
            for rid,r in records.items()}
    payload=dict(counts={s:len(v) for s,v in dict(train=train,**splits).items()},
                 authors={s:len(v) for s,v in zip(('train','val','test'),author_sets)},
                 stage_audit=audit,numeric=checks,diagnostics=diagnosis(train,splits,vectors))
    for s,assess in splits.items():
        payload[s]=dict(text=matrix([(train,assess)],ARMS,vectors,'text'),
                        style=matrix([(train,assess)],ARMS,vectors,'style'))
    prior.save_matrix(payload,OUT)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    run()
