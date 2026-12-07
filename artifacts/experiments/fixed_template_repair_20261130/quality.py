"""Independent frozen semantic screen and numeric provenance by stage."""
from collections import Counter
import json
import re
import sys

from repair import EXP,HERE,load_repaired,quality_samples
sys.path.insert(0,str(EXP/'narrative_guard_audit_20261129'))
from audit_guards import NARRATIVE,score

CHECK=('Uniform','Soft','Strict','SoftRevised','Iterative','ClaimList')
NUMBER=re.compile(r'\b\d+(?:[.,]\d+)*\b')


def run():
    items,_=load_repaired()
    dev,held=quality_samples(items)
    rows=[dict(row_id=f'{r["id"]}/{a}',condition=a,original=r['text']['Original'],
               rewrite=r['text'][a],truncated=False) for r in held for a in CHECK]
    recorded=[]
    lookup={r['id']:r for r in held}
    for row,val in zip(rows,score(rows)):
        rid,arm=row['row_id'].rsplit('/',1)
        source=lookup[rid]
        nums=set(NUMBER.findall(row['original']))
        extracted=set(NUMBER.findall(' '.join(v or '' for v in source['slots'].values())))
        rendered=set(NUMBER.findall(row['rewrite']))
        recorded.append(dict(id=rid,arm=arm,full=val['passed']=='True',
          nli=val['guard_bidirectional_nli']=='True',
          narrative=all(val[f'guard_{g}']=='True' for g in NARRATIVE),
          fails=val['rejection_reasons'].split('|') if val['rejection_reasons'] else [],
          numbers_lost_in_extraction=sorted(nums-extracted),
          numbers_lost_after_render=sorted((nums&extracted)-rendered),
          numbers_added_in_extraction=sorted(extracted-nums),
          numbers_absent_from_output=sorted(nums-rendered),
          exact_units=source['trace']['source_coverage'].get(arm),
          source_units=len(source['trace']['claims'])))
    summary={}
    for arm in CHECK:
        group=[r for r in recorded if r['arm']==arm]
        summary[arm]=dict(n=len(group),full=sum(r['full'] for r in group),
            nli=sum(r['nli'] for r in group),narrative=sum(r['narrative'] for r in group),
            sources_missing_number=sum(bool(r['numbers_absent_from_output']) for r in group),
            failures=dict(Counter(f for r in group for f in r['fails'])))
    with (HERE/'quality.json').open('x',encoding='utf-8') as f:
        json.dump(dict(dev_ids=[r['id'] for r in dev],held_ids=[r['id'] for r in held],
                       summary=summary,records=recorded),f,indent=2)


if __name__=='__main__':
    run()
