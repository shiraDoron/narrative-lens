"""Evaluate a frozen adversarial set and export separate blinded Train review packets."""
import csv
import hashlib
import json
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
EXPERIMENTS=HERE.parent
sys.path.insert(0,str(EXPERIMENTS/'narrative_guard_audit_20261129'))
from audit_guards import NARRATIVE, score

PILOT=EXPERIMENTS/'narrative_guard_audit_20261129/train8_pilot.json'
AXES=('claim','responsibility','causality','stance','legitimacy','value_framing')


def write_csv(path,fields,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def packets():
    rows=json.loads(PILOT.read_text(encoding='utf-8'))['rows']
    pairs=[r for r in rows if r['condition'] in ('Style','Minimal_v3','backtranslation','sentence_lock')]
    assert len(pairs)==32
    key=[]
    public=[]
    for row in pairs:
        rid=f'NR-{hashlib.sha256(row["row_id"].encode()).hexdigest()[:12]}'
        key.append(dict(review_id=rid,source_pair=row['row_id'],arm=row['condition']))
        public.append(dict(review_id=rid,original=row['original'],rewrite=row['rewrite'],
                           **{axis:'' for axis in AXES},evidence='',reviewer_id='',
                           reviewer_type='',assistance_used=''))
    for role,seed in [('A',77029),('B',77030)]:
        ordered=public.copy()
        random.Random(seed).shuffle(ordered)
        write_csv(HERE/f'NARRATIVE_REVIEW_{role}.csv',list(public[0]),ordered)
    write_csv(HERE/'COORDINATOR_KEY.csv',list(key[0]),key)


def evaluate():
    path=HERE/'hard_controls.json'
    controls=json.loads(path.read_text(encoding='utf-8-sig'))
    rows=[dict(row_id=f'hard-{i:02}-{label}',condition='hard_control',original=original,
               rewrite=variant,truncated=False,expected=label,axis=axis)
          for i,(axis,original,preserved,changed) in enumerate(controls)
          for label,variant in [('preserved',preserved),('changed',changed)]]
    records=[]
    for row,result in zip(rows,score(rows)):
        records.append(dict(**row,nli=result['guard_bidirectional_nli']=='True',
                            full=result['passed']=='True',
                            min_entailment=min(float(result['entailment_forward']),
                                               float(result['entailment_reverse'])),
                            lexical=all(result[f'guard_{a}']=='True' for a in NARRATIVE),
                            failure_reasons=result['rejection_reasons']))
    (HERE/'hard_results.json').write_text(json.dumps(dict(control_sha256=hashlib.sha256(
        path.read_bytes()).hexdigest(),records=records),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    packets()
    evaluate()
