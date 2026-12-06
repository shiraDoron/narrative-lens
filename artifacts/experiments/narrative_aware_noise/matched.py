"""Controlled Few-Shot matched cross-prediction and private review of edits."""
import argparse
import csv
import json
from pathlib import Path
import random

from noise import HERE,OLD,SEEDS,classification,load,model,neutralize,RULES,transitions


def run(corpus_path,destination):
    rows=[r for r in load()[0] if r['split']=='train']
    few={r['source_id']:r['rewrite'] for r in map(json.loads,corpus_path.read_text(encoding='utf-8').splitlines())
         if r['split']=='train'}
    map_id=json.loads((OLD/'direct20_source_map.json').read_text())
    path=HERE.parent/'controlled_few_shot'/'rewrites.tsv'
    with path.open(encoding='utf-8-sig',newline='') as f:
        control={map_id[i]:s for i,a,_,s in csv.reader(f,delimiter='\t') if a=='Controlled'}
    arms=('Original','FewShot','ControlledFewShot','NoiseNeutral')
    traces={a:[] for a in arms}
    for r in rows:
        if r['id'] not in control:
            continue
        fit=[t for t in rows if t['author']!=r['author']]
        clf=model('text',SEEDS[0]).fit([t['text']['Original'] for t in fit],[t['label'] for t in fit])
        source=r['text']['Original']
        edited,applied=neutralize(source,RULES)
        for a,s in zip(arms,(source,few[r['id']],control[r['id']],edited)):
            traces[a].append(dict(id=r['id'],author=r['author'],truth=r['label'],prediction=str(clf.predict([s])[0]),
                p_right=float(clf.predict_proba([s])[0,list(clf.classes_).index('Right-wing')]),
                changed=s!=source,rules=applied if a=='NoiseNeutral' else []))
    result={a:dict(**classification(traces[a]),**transitions(traces[a],traces['Original'])) for a in arms}
    path=destination/'matched_controlled.json'
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    edits=[]
    for r in load()[0]:
        if r['split'] not in ('train','val'):
            continue
        src=r['text']['Original']
        edited,applied=neutralize(src,RULES)
        if applied:
            edits.append((r['id'],src,edited))
    random.Random(602).shuffle(edits)
    with (destination/'noise_blind_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(('review_id','source','candidate'))
        w.writerows((f'NN{i:03}',s,c) for i,(_,s,c) in enumerate(edits,1))
    return result,len(edits)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--corpus',type=Path,default=OLD/'fs209_results'/'corpus.jsonl')
    parser.add_argument('--out',type=Path,default=HERE/'local'/'noise')
    args=parser.parse_args()
    print(run(args.corpus,args.out)[1])
