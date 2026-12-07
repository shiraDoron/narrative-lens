"""Score a fixed source sample with the independent frozen preservation screen."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from evaluate import BASE,FIXED,HERE,load,read_records

sys.path.insert(0,str(HERE.parent/'narrative_guard_audit_20261129'))
from audit_guards import NARRATIVE,score


def digest(value):
    return sha256(f'fixed-template-qc-20261130:{value}'.encode()).hexdigest()


def sample(items):
    by_author=defaultdict(list)
    for r in items:
        if r['split']=='train':
            by_author[r['author']].append(r)
    return [r for group in by_author.values()
            for r in sorted(group,key=lambda r:digest(r['id']))[:2]]


def run(extractions,out):
    items,_=load()
    variants=read_records(extractions,items)
    chosen=sample(items)
    if not all(r['id'] in variants for r in chosen):
        raise ValueError('The fixed quality sample is not available yet')
    rows=[dict(row_id=f'{r["id"]}/{arm}',condition=arm,original=r['text']['Original'],
               rewrite=r['text'][arm],truncated=variants[r['id']]['truncation_suspected'])
          for r in chosen for arm in FIXED]
    measured=score(rows)
    sources={r['id']:dict(id=r['id'],arms={}) for r in chosen}
    for row,result in zip(rows,measured):
        source,arm=row['row_id'].rsplit('/',1)
        a,b=row['original'],row['rewrite']
        nums=lambda text:set(re.findall(r'\b\d+(?:[.,]\d+)*\b',text))
        sources[source]['arms'][arm]=dict(full_pass=result['passed']=='True',
            nli_pass=result['guard_bidirectional_nli']=='True',
            nli_min=min(float(result['entailment_forward']),float(result['entailment_reverse'])),
            narrative_pass=all(result[f'guard_{tag}']=='True' for tag in NARRATIVE),
            failures=result['rejection_reasons'],numerals_removed=sorted(nums(a)-nums(b)),
            numerals_added=sorted(nums(b)-nums(a)),
            forward=float(result['entailment_forward']),reverse=float(result['entailment_reverse']))
    summary={}
    for arm in FIXED:
        assessments=[r['arms'][arm] for r in sources.values()]
        summary[arm]=dict(n=len(assessments),full=sum(r['full_pass'] for r in assessments),
            nli=sum(r['nli_pass'] for r in assessments),narrative=sum(r['narrative_pass'] for r in assessments),
            failures=dict(Counter(tag for r in assessments for tag in r['failures'].split('|') if tag)))
    data=dict(summary=summary,sources=list(sources.values()),
        selection='Two sources per Train author by fixed source-ID hash. No output-dependent sampling.')
    with out.open('x',encoding='utf-8') as f:
        json.dump(data,f,indent=2)
        f.write('\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extractions',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    run(args.extractions,args.output)
