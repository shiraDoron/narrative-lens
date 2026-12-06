"""Score the supplementary blind review with all ten frozen classifiers."""
import csv,json
from pathlib import Path
from statistics import mean,pstdev
import sys
import joblib
from sklearn.metrics import accuracy_score,f1_score
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import HERE as NOISE,SEEDS,digest
work=HERE/'local'
windows={r['review_id']:r for r in map(json.loads,(work/'supplementary_blind.jsonl').read_text(encoding='utf-8').splitlines())}
lookup=json.loads((work/'supplementary_batch_map.json').read_text())
meta={r['id']:r['author'] for r in map(json.loads,(work/'supplementary_windows.jsonl').read_text(encoding='utf-8').splitlines())}
with (work/'supplementary_review.tsv').open(encoding='utf-8-sig',newline='') as f:
    reviewed={i:(l,e,s) for i,l,e,s in csv.reader(f,delimiter='\t')}
assert set(reviewed)==set(windows)
eligible=[i for i,(l,e,s) in reviewed.items() if l in ('L','R')]
independent={r['id']:r['label'] for r in map(json.loads,(work/'supplementary_ai.jsonl').read_text(encoding='utf-8').splitlines())}
labels=['Left-wing','Right-wing']
models=NOISE/'local'/'models'
manifest=json.loads((NOISE/'frozen_models_manifest.json').read_text())
assert all(digest(models/n)==h for n,h in manifest['files'].items())
y=[labels[reviewed[i][0]=='R'] for i in eligible]
counts={}
trace={}
for a in ('Original','FewShot'):
    for b in ('Original','FewShot'):
        results=[]
        for seed in SEEDS:
            est=joblib.load(models/f'{a}-{seed}.joblib')
            p=est.predict([windows[i]['text'] if b=='Original' else reviewed[i][2] for i in eligible])
            results.append(dict(accuracy=accuracy_score(y,p),f1=f1_score(y,p,labels=labels,average='macro',zero_division=0)))
            if seed==SEEDS[0]:
                trace[a+'/'+b]=[dict(review_id=i,author=meta[lookup[i]],proposed=label,predicted=str(pred))
                    for i,label,pred in zip(eligible,y,p)]
        counts[a+'/'+b]=dict(seeds=results,mean_f1=mean(s['f1'] for s in results),sd_f1=pstdev(s['f1'] for s in results))
(work/'supplementary_predictions.json').write_text(json.dumps(trace,indent=2),encoding='utf-8')
(HERE/'supplementary_results.json').write_text(json.dumps(dict(pilot=len(reviewed),binary=len(eligible),
    ambiguous=sum(l=='A' for l,_,_ in reviewed.values()),insufficient=sum(l=='U' for l,_,_ in reviewed.values()),
    human_verified=0,independently_ai_reviewed=len(independent),
    ai_concordant_binary=sum(independent.get(i)==reviewed[i][0] for i in eligible),results=counts),indent=2),encoding='utf-8')
