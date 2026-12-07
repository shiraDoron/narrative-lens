"""Run frozen checkpoints on the new windows and reuse only exact prior rewrite pairs."""
from collections import Counter
import json,sys
from pathlib import Path
import joblib
import numpy as np
from sklearn.metrics import accuracy_score,f1_score

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import HERE as NOISE,SEEDS,digest

def write_summary(summary,author_counts):
    if 'ai_decisions_by_author' in summary:
        raise ValueError('Author-level decisions must remain local')
    (HERE/'local'/'external100_author_distribution.json').write_text(
        json.dumps(author_counts,indent=2),encoding='utf-8')
    (HERE/'external100_results.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


def run():
    work=HERE/'local'
    old=json.loads((NOISE/'local'/'external_dev'/'scored_pilot.json').read_text(encoding='utf-8'))
    canon=lambda s:' '.join(s.split())
    reviewed={canon(r['Original']):r for r in old['rows']}
    data=[json.loads(x) for x in (work/'external100_selected.jsonl').read_text(encoding='utf-8').splitlines()]
    proposals_file=work/'external100_suggestions.jsonl'
    suggested={r['id']:r for r in map(json.loads,proposals_file.read_text(encoding='utf-8').splitlines())} if proposals_file.exists() else {}
    controls=json.loads((HERE/'external_label_controls.json').read_text())
    control_failed=[r['id'] for r in controls if r['predicted']!=r['expected']]
    models=NOISE/'local'/'models'
    manifest=json.loads((NOISE/'frozen_models_manifest.json').read_text())
    assert all(digest(models/n)==h for n,h in manifest['files'].items())
    reuse=[(r,reviewed[canon(r['text'])]) for r in data if canon(r['text']) in reviewed]
    binary={'L':'Left-wing','R':'Right-wing'}
    pick=[(r,q) for r,q in reuse if q['proposed'] in binary]
    outputs={}
    metrics={}
    proposal_scores={}
    for a in ('Original','FewShot'):
        for seed in SEEDS:
            clf=joblib.load(models/f'{a}-{seed}.joblib')
            probabilities=clf.predict_proba([r['text'] for r in data])
            outputs[f'{seed}/{a}/Original']=[dict(id=r['id'],author=r['author'],result=str(clf.classes_[i]),
                p_right=float(q[1])) for r,q,i in zip(data,probabilities,np.argmax(probabilities,axis=1))]
            proposed=[(x,suggested[x['id']]['label']) for x in outputs[f'{seed}/{a}/Original']
                      if x['id'] in suggested and suggested[x['id']]['label'] in binary]
            if proposed and not control_failed:
                y=[binary[label] for _,label in proposed]; pred=[x['result'] for x,_ in proposed]
                proposal_scores[f'{seed}/{a}']=dict(n=len(y),accuracy=accuracy_score(y,pred),
                    macro_f1=f1_score(y,pred,labels=list(binary.values()),average='macro',zero_division=0))
            for b in ('Original','FewShot'):
                if not pick:
                    continue
                p=clf.predict([r['text'] if b=='Original' else q['FewShot'] for r,q in pick])
                y=[binary[q['proposed']] for r,q in pick]
                metrics[f'{seed}/{a}/{b}']=dict(n=len(p),accuracy=accuracy_score(y,p),
                    macro_f1=f1_score(y,p,labels=list(binary.values()),average='macro',zero_division=0))
    (work/'external100_predictions.json').write_text(json.dumps(outputs,indent=2),encoding='utf-8')
    author_counts={a:dict(Counter(suggested[r['id']]['label'] for r in data
        if r['author']==a and r['id'] in suggested)) for a in sorted({r['author'] for r in data})}
    summary=dict(n=len(data),num_unscored_final=0,matching_previous_rewrites=len(reuse),
        matched_previous_binary=len(pick),sized_ai_evidence=len(suggested),
        original_input_ai_proposal_metrics=proposal_scores,
        label_counts=dict(Counter(r['label'] for r in suggested.values())),human_verified=0,control_failed=control_failed,
        performance_matched_proposals=metrics)
    write_summary(summary,author_counts)
    print({k:v for k,v in summary.items() if 'metrics' not in k and 'performance' not in k})

if __name__=='__main__':
    run()
