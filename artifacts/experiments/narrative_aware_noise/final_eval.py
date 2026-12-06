"""External four-arm evaluation on explicitly released, human-labelled records."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import f1_score
from noise import HERE, SEEDS, classification, digest, load
from intake import normalize

LABELS=['Left-wing','Right-wing']


def run(dataset,release,models,output):
    authorization=json.loads(release.read_text(encoding='utf-8'))
    manifest=HERE/'frozen_models_manifest.json'
    assert authorization['dataset_sha256']==digest(dataset)
    assert authorization['model_manifest_sha256']==digest(manifest)
    assert authorization['policy_sha256']==digest(HERE/'noise.py')
    assert authorization['fewshot_examples_sha256']==json.loads(manifest.read_text())['examples_sha256']
    rows=[json.loads(line) for line in dataset.read_text(encoding='utf-8').splitlines()]
    assert len(rows)==len({r['id'] for r in rows})
    authors=sorted({r['author'] for r in rows})
    assert len(authors)>=4, 'Candidate intake does not have enough independent author clusters'
    assert all(r['label'] in LABELS and len(set(r['human_raters']))>=2 and r['adjudication_id']
               and r['split']=='final' and r['original'].strip() and r['fewshot'].strip() for r in rows)
    assert set(authors)==set(authorization['authors'])
    historical={r['author'] for r in load()[0]}
    canonical=lambda s:tuple(normalize(s.replace('-',' ')))
    assert not {canonical(a) for a in authors}&{canonical(a) for a in historical}
    assert not {canonical(a) for a in authors}&{canonical(a) for a in authorization['development_authors']}
    assert {r['label'] for r in rows}==set(LABELS)
    assert not output.exists()
    assert all(digest(models/name)==h for name,h in json.loads(manifest.read_text())['files'].items())
    variants=('Original','FewShot')
    pairs=[(a,b) for a in variants for b in variants]
    keys={'Original':'original','FewShot':'fewshot'}
    counts=np.zeros((len(authors),len(SEEDS),len(pairs),2,2),dtype=int)
    traces={}
    for sj,seed in enumerate(SEEDS):
        for a in variants:
            est=joblib.load(models/f'{a}-{seed}.joblib')
            for b in variants:
                arm=pairs.index((a,b))
                p=est.predict([r[keys[b]] for r in rows])
                for r,y in zip(rows,p):
                    counts[authors.index(r['author']),sj,arm,LABELS.index(r['label']),LABELS.index(y)]+=1
                traces[f'{seed}/{a}/{b}']=[dict(id=r['id'],truth=r['label'],author=r['author'],prediction=str(y)) for r,y in zip(rows,p)]
    rng=np.random.default_rng(602)
    w=rng.multinomial(len(authors),np.full(len(authors),1/len(authors)),size=2000)
    bootstrap=np.einsum('da,askij->dskij',w,counts)
    den=bootstrap.sum(-2)+bootstrap.sum(-1)
    score=np.divide(2*np.diagonal(bootstrap,axis1=-2,axis2=-1),den,
        out=np.zeros_like(den,dtype=float),where=den>0).mean(axis=(1,3))
    metrics={}
    for i,(a,b) in enumerate(pairs):
        rs=traces[f'{SEEDS[0]}/{a}/{b}']
        metrics[a+'/'+b]=dict(**classification(rs),ci=np.quantile(score[:,i],[.025,.975]).tolist(),
            delta_ci=np.quantile(score[:,i]-score[:,0],[.025,.975]).tolist(),
            by_author={x:classification([r for r in rs if r['author']==x]) for x in authors},
            by_label={l:sum(r['prediction']==l for r in rs if r['truth']==l)/sum(r['truth']==l for r in rs)
                      for l in LABELS})
    with output.open('x',encoding='utf-8') as f:
        json.dump(dict(metrics=metrics,traces=traces),f,indent=2)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    for name in ('dataset','release','models','output'):
        cli.add_argument(name,type=Path)
    run(**vars(cli.parse_args()))
