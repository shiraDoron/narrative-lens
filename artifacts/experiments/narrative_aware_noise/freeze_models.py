"""Reproducible freeze of the two historical lexical pipelines, with external holdout lock."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys

import joblib
import sklearn
from noise import HERE, OLD, load, model, SEEDS, digest


def train_models(corpus_path, frozen):
    records={r['source_id']:r for r in map(json.loads,corpus_path.read_text(encoding='utf-8').splitlines())
             if r['split']=='train'}
    train=[r for r in load()[0] if r['split']=='train']
    assert len(train)==len(records)==96
    assert all(records[r['id']]['source']==r['text']['Original'] for r in train)
    frozen.mkdir(parents=True,exist_ok=True)
    h=hashlib.sha256()
    for r in train:
        h.update(json.dumps([r['id'],r['label'],r['text']['Original'],records[r['id']]['rewrite']]).encode())
    for seed in SEEDS:
        for arm in ('Original','FewShot'):
            est=model('text',seed).fit([r['text']['Original'] if arm=='Original' else records[r['id']]['rewrite']
                                       for r in train],[r['label'] for r in train])
            joblib.dump(est,frozen/f'{arm}-{seed}.joblib')
    manifest=dict(n=96,train_binding_sha256=h.hexdigest(),examples_sha256=digest(OLD/'TARGET_FEWSHOT.md'),
        sklearn=sklearn.__version__,python=sys.version.split()[0],seeds=list(SEEDS),
        files={p.name:digest(p) for p in sorted(frozen.glob('*.joblib'))})
    (HERE/'frozen_models_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--corpus',type=Path,default=OLD/'fs209_results'/'corpus.jsonl')
    cli.add_argument('--local',type=Path,default=HERE/'local'/'models')
    args=cli.parse_args()
    train_models(args.corpus,args.local)
