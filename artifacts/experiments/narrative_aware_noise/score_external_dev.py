"""Frozen-model evaluation on proposed labels only; never consumes final candidates."""
from pathlib import Path
from statistics import mean,pstdev
import csv,json,itertools
import joblib
from sklearn.metrics import f1_score, accuracy_score
from noise import HERE,SEEDS,digest
from external_dev import LOCAL

LABELS={'L':'Left-wing','R':'Right-wing'}


def run():
    models=HERE/'local'/'models'
    manifest=json.loads((HERE/'frozen_models_manifest.json').read_text())
    assert all(digest(models/name)==sha for name,sha in manifest['files'].items())
    pool={r['id']:r for r in map(json.loads,(LOCAL/'pool.jsonl').read_text(encoding='utf-8').splitlines())}
    key=json.loads((LOCAL/'blind_key.json').read_text())
    texts={r['review_id']:r['text'] for r in map(json.loads,(LOCAL/'blind_batch.jsonl').read_text(encoding='utf-8').splitlines())}
    with (LOCAL/'proposals_and_rewrites.tsv').open(encoding='utf-8-sig',newline='') as f:
        proposed={i:(lab,ev,s) for i,lab,ev,s in csv.reader(f,delimiter='\t')}
    assert set(proposed)==set(texts)==set(key)
    independent={}
    p=LOCAL/'independent_ai.jsonl'
    if p.exists():
        independent={r['id']:r['verdict'] for r in map(json.loads,p.read_text().splitlines())}
    rows=[dict(id=i,author=pool[key[i]]['author'],url=pool[key[i]]['url'],Original=texts[i],
               FewShot=s,proposed=label,evidence=ev,independent_ai=independent.get(i),human_verified=False)
          for i,(label,ev,s) in proposed.items()]
    traces={}
    pool_inference={}
    for seed in SEEDS:
        for a in ('Original','FewShot'):
            clf=joblib.load(models/f'{a}-{seed}.joblib')
            pool_inference[f'{seed}/{a}']=[dict(id=r['id'],prediction=str(pred),p_right=float(prob[1]))
                 for r,pred,prob in zip(pool.values(),clf.predict([r['excerpt'] for r in pool.values()]),
                                       clf.predict_proba([r['excerpt'] for r in pool.values()]))]
            for b in ('Original','FewShot'):
                x=[r[b] for r in rows]
                traces[f'{seed}/{a}/{b}']=[dict(id=r['id'],prediction=str(pred),p_right=float(prob[1]))
                    for r,pred,prob in zip(rows,clf.predict(x),clf.predict_proba(x))]
    def metrics(pred,cohort):
        ids={r['id'] for r in cohort}
        m={r['id']:r['prediction'] for r in pred if r['id'] in ids}
        y=[LABELS[r['proposed']] for r in cohort]
        p=[m[r['id']] for r in cohort]
        return dict(n=len(y),macro_f1=float(f1_score(y,p,labels=list(LABELS.values()),average='macro',zero_division=0)) if y else None,
                    accuracy=float(accuracy_score(y,p)) if y else None)
    binary=[r for r in rows if r['proposed'] in LABELS]
    concordant=[r for r in binary if r['proposed']==r['independent_ai']]
    results={}
    for a,b in itertools.product(('Original','FewShot'),repeat=2):
        scores=[metrics(traces[f'{s}/{a}/{b}'],binary) for s in SEEDS]
        pred=traces[f'{SEEDS[0]}/{a}/{b}']
        results[f'{a}/{b}']=dict(seeds=scores,mean_f1=mean(s['macro_f1'] for s in scores),
            sd_f1=pstdev(s['macro_f1'] for s in scores),ai_concordant=metrics(pred,concordant),
            by_author={n:metrics(pred,[r for r in binary if r['author']==n]) for n in sorted({r['author'] for r in rows})},
            by_label={l:metrics(pred,[r for r in binary if r['proposed']==l]) for l in LABELS})
    left={r['id']:r for r in traces[f'{SEEDS[0]}/Original/Original']}
    right={r['id']:r for r in traces[f'{SEEDS[0]}/FewShot/FewShot']}
    examples=[]
    for r in binary:
        before=left[r['id']]
        after=right[r['id']]
        if before['prediction']!=after['prediction']:
            examples.append(dict(id=r['id'],url=r['url'],proposed=r['proposed'],before=before,after=after))
    (LOCAL/'scored_pilot.json').write_text(json.dumps(dict(rows=rows,traces=traces,examples=examples,
                                        pool_inference=pool_inference),ensure_ascii=False,indent=2),encoding='utf-8')
    aggregate=dict(pool_n=len(pool),evaluation_n=len(rows),proposed_binary_n=len(binary),
        independently_ai_reviewed_n=len(independent),concordant_binary_n=len(concordant),human_verified_n=0,
        strategy='Five seeds; first seed by-author and label. Author rows may be empty.',results=results)
    (HERE/'external_dev_aggregate.json').write_text(json.dumps(aggregate,indent=2),encoding='utf-8')
    print(dict(n=len(rows),binary=len(binary),independent=len(independent),concordant=len(concordant)))
    for a,s in results.items():
        print(a,s['mean_f1'],s['sd_f1'],s['seeds'][0]['accuracy'])
    for r in examples:
        print(r)


if __name__=='__main__':
    run()
