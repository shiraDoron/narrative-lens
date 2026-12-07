"""Audit an exploratory mixed-generator selection policy and matched author probes."""
import json
from pathlib import Path
import random
import sys
from time import perf_counter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_guard_audit_20261129'))
from audit_guards import score
sys.path.insert(0,str(HERE.parent/'styleremix_20261122'))
from compare import BANK, MINIMAL, NEAR_DUP_THRESHOLD, get_shingles, jaccard, load_features
from compare import read, make_pipeline, StandardScaler, LogisticRegression

SEEDS=(7,42,123,2026,31415)
PILOT=HERE.parent/'narrative_guard_audit_20261129/train8_pilot.json'


def run():
    started=perf_counter()
    rows=json.loads(PILOT.read_text(encoding='utf-8'))['rows']
    screens=score(rows)
    elapsed=perf_counter()-started
    pool={}
    for r,s in zip(rows,screens):
        source,arm=r['row_id'].rsplit('/',1)
        pool.setdefault(source,{})[arm]={**r,
            'nli':min(float(s['entailment_forward']),float(s['entailment_reverse'])),
            'passes':s['passed']=='True'}
    selection={}
    counts={}
    for identifier,arms in pool.items():
        style=arms['Style']
        gated=style if style['nli']>=.6 else arms['Original']
        eligible=[r for k,r in arms.items() if k!='Original' and r['passes'] and r['changed']]
        choice=max(eligible,key=lambda r:r['nli']) if eligible else arms['Original']
        selection[identifier]={'Style':style,'Style_NLI':gated,'Mixed_joint_selection':choice}
        for method,r in selection[identifier].items():
            c=counts.setdefault(method,dict(n=0,joint=0,fallback=0,passed=0,selected={}))
            c['n']+=1
            c['joint']+=bool(r['passes'] and r['changed'])
            c['fallback']+=r['condition']=='Original'
            c['passed']+=r['passes']
            c['selected'][r['condition']]=c['selected'].get(r['condition'],0)+1

    bank=read(BANK)
    if {r['split'] for r in bank}!={'train'}:
        raise ValueError('Expected a Train reference bank')
    historical=read(MINIMAL/'analysis_cohort.csv')
    if {r['split'] for r in historical}!={'train'}:
        raise ValueError('Expected Train queries')
    cohort={r['row_id']:r for r in historical}
    all_ids=set(cohort)
    urls={r['source_url'] for r in read(HERE.parent/'minimal_meaning_v1_20261117/TRAIN_POOL_202.csv')
          if r['ID'] in all_ids}
    q=[get_shingles(r['rewrite']) for r in rows]
    reference=[r for r in bank if r['ID'] not in all_ids and r['source_url'] not in urls
               and not any(jaccard(get_shingles(r['Original']),x)>=NEAR_DUP_THRESHOLD for x in q)]
    assert len({r['article_group'] for r in reference})==len(reference)
    feature,_=load_features()
    groups={}
    for r in reference:
        groups.setdefault(r['author'],[]).append(feature(r['Original']))
    per_author=min(map(len,groups.values()))
    authors=sorted(groups)
    query={i:{'Original':feature(pool[i]['Original']['rewrite']),
             **{m:feature(r['rewrite']) for m,r in selection[i].items()}} for i in pool}
    predictions=[]
    for seed in SEEDS:
        rng=random.Random(seed)
        x=[f for a in authors for f in rng.sample(groups[a],per_author)]
        y=[a for a in authors for _ in range(per_author)]
        probe=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=2000,random_state=seed))
        probe.fit(x,y)
        for i,features in query.items():
            actual=cohort[i]['author']
            for method,value in features.items():
                guess=str(probe.predict([value])[0])
                predictions.append(dict(seed=seed,id=i,method=method,predicted=guess,
                                        correct=guess==actual))
    payload=dict(policy=counts,raw_candidates_rejected=sum(not r['passes'] for arms in pool.values()
                        for k,r in arms.items() if k!='Original'),
                 candidates_per_source=4,score_wall_seconds=elapsed,score_rows=len(rows),
                 reference_total=len(reference),reference_per_author_per_seed=per_author,
                 seeds=SEEDS,predictions=predictions)
    (HERE/'selection_results.json').write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
