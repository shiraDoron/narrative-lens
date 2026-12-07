"""Apply one matched CPU generator pilot to eight non-quarantined historical Train sources."""
import csv
import importlib.util
import json
import os
from pathlib import Path
import re
from statistics import mean

from audit_guards import NARRATIVE, STUDY, score
from pilot_anchors import MODELS, protect, torch, translate

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'minimal_followup_20261117'
QUARANTINE=HERE.parent/'styleremix_20261122/summary.json'
ARMS=('Original','Style','Minimal_v3','backtranslation','sentence_lock')
CUES=re.compile(r'\b(?:no|not|never|may|might|could|must|will|shall|because|caused|said|claims?|reported)\b|\d',re.I)


def run():
    os.environ['HF_HUB_OFFLINE']='1'
    torch.set_num_threads(min(4,torch.get_num_threads()))
    with (BASE/'analysis_cohort.csv').open(encoding='utf-8-sig',newline='') as f:
        cohort=list(csv.DictReader(f))
    if len(cohort)!=9 or {r['split'] for r in cohort}!={'train'}:
        raise ValueError('Expected the frozen nine-source Train pilot')
    excluded=set(json.loads(QUARANTINE.read_text())['quarantined_query_ids'])
    ids=[r['row_id'] for r in cohort if r['row_id'] not in excluded]
    assert len(ids)==8
    saved=[json.loads(line) for line in (BASE/'generated_rewrites.jsonl').read_text(encoding='utf-8').splitlines()]
    by_id={(r['row_id'],r['condition']):r for r in saved}
    sentence_groups=[]
    for row_id in ids:
        source=by_id[row_id,'Original']['original']
        sentence_groups.append(re.split(r'(?<=[.!?])\s+',source.strip()))
    vocab=sorted({s for group in sentence_groups for s in group})
    translated=dict(zip(vocab,translate(translate(vocab,MODELS[0]),MODELS[1])))
    rows=[]
    locks={}
    for row_id,group in zip(ids,sentence_groups):
        original=by_id[row_id,'Original']['original']
        locks[row_id]=[bool(protect(sentence) or CUES.search(sentence)) for sentence in group]
        rewritten={a:by_id[row_id,a]['rewrite'] for a in ARMS[:3]}
        rewritten['backtranslation']=' '.join(translated[sentence] for sentence in group)
        rewritten['sentence_lock']=' '.join(
            sentence if lock else translated[sentence] for sentence,lock in zip(group,locks[row_id]))
        rows.extend(dict(row_id=f'{row_id}/{method}', condition=method,
                         original=original,rewrite=rewritten[method],truncated=False) for method in ARMS)
    spec=importlib.util.spec_from_file_location('frozen_style_study',STUDY)
    metrics=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metrics)
    scored=[]
    for row,screen in zip(rows,score(rows)):
        style=metrics.style_metrics(row['original'],row['rewrite'])
        scored.append(dict(**row,preserved=screen['passed']=='True',
                           narrative=all(screen[f'guard_{k}']=='True' for k in NARRATIVE),
                           changed=style['substantial_style_change'],edit=style['word_edit_fraction'],
                           failure_reasons=screen['rejection_reasons']))
    summary={}
    for arm in ARMS:
        group=[r for r in scored if r['condition']==arm]
        summary[arm]=dict(n=len(group),preserved=sum(r['preserved'] for r in group),
                          narrative=sum(r['narrative'] for r in group),changed=sum(r['changed'] for r in group),
                          joint=sum(r['preserved'] and r['changed'] for r in group),
                          unchanged=sum(r['original']==r['rewrite'] for r in group),
                          mean_edit=mean(r['edit'] for r in group))
    (HERE/'train8_pilot.json').write_text(json.dumps(dict(summary=summary,locks=locks,
        rows=scored,note='Exploratory historical Train subset; identical automatic screening; no human labels.'),
        indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
