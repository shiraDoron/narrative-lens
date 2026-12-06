"""Describe cue prevalence by paired outcome. No inference or labels in the edit policy."""
from collections import Counter
import json
import re
from noise import HERE, OLD, DATELINE

PATTERNS={
    'location_header':DATELINE,
    'negation':re.compile(r"\b(?:no|not|never|cannot)\b|n['’]t\b",re.I),
    'quoted_material':re.compile(r'["“”]'),
    'question':re.compile(r'\?'),
    'modal_or_qualifier':re.compile(r'\b(?:may|might|perhaps|probably|could|apparently|seems?)\b',re.I),
    'explicit_link':re.compile(r'\b(?:because|therefore|unless|although|due to)\b',re.I),
    'numeric_anchor':re.compile(r'\b\d'),
}


def run():
    local=HERE/'local'/'noise'
    sources={r['source_id']:r['source'] for r in map(json.loads,
        (OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
    result={}
    private={}
    for split in ('train_loao','development'):
        preds=json.loads((local/f'{split}_predictions.json').read_text())
        base={r['id']:r for r in preds['Original']}
        summaries={}
        private[split]={}
        for arm in ('FewShot','NoiseNeutral'):
            group={}
            cases=[]
            for r in preds[arm]:
                before=base[r['id']]
                flips=(before['prediction']==r['truth'],r['prediction']==r['truth'])
                outcome={(False,True):'fixed',(True,False):'harmed',(True,True):'stable_correct',
                         (False,False):'stable_error'}[flips]
                tags=[name for name,p in PATTERNS.items() if p.search(sources[r['id']])]
                group.setdefault(outcome,Counter()).update(['n',*tags])
                cases.append(dict(id=r['id'],outcome=outcome,tags=tags,confidence_right_before=before['p_right'],
                                  confidence_right_after=r['p_right']))
            summaries[arm]=group
            private[split][arm]=cases
        result[split]=summaries
    (local/'case_taxonomy.json').write_text(json.dumps(private,indent=2),encoding='utf-8')
    (HERE/'taxonomy_aggregate.json').write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__=='__main__':
    run()
