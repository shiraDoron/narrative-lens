"""Assemble deidentified verified-source comparison candidates and record exclusions."""
import csv,json
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
local=HERE/'local'
data={r['id']:r for r in map(json.loads,(local/'window_audit.jsonl').read_text(encoding='utf-8').splitlines())}
a=json.loads((local/'new_context_key.json').read_text())
b=json.loads((local/'unflagged_key.json').read_text())
original={r['source_id']:r['source'] for r in map(json.loads,(HERE.parents[1]/'fixed_template_repair_20261130/fs209_results/corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split'] in ('train','val')}
notes={}
for name in ('context_adjudication','context_supplement'):
    with (local/f'{name}.tsv').open(encoding='utf-8-sig',newline='') as f:
        notes.update({r['review_id']:r for r in csv.DictReader(f,delimiter='\t')})
pairs=[
 dict(kind='same_author_different_frames',first=data[a['C07']]['text'],second=data[a['C08']]['text'],
      frame1='individual gun-rights constraints',frame2='prosecutorial independence and accountability'),
 dict(kind='same_topic_different_frames',first=data[a['C04']]['text'],second=original['creators:424146'],
      frame1='rejects treating religious identity as evidence',frame2='focuses on reported terror-related stance and responsibility'),
]
assert data[a['C07']]['author']==data[a['C08']]['author']
(local/'crossed_frame_additions.json').write_text(json.dumps(pairs,ensure_ascii=False,indent=2),encoding='utf-8')
review=[]
for rid,key in sorted({**a,**b}.items()):
    if notes[rid]['decision']=='Excluded':
        continue
    review.append(dict(review_id=rid,text=data[key]['text']))
(local/'advanced_model1_annotation_blind.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in review),encoding='utf-8')
out=dict(checked=len(notes),decisions=Counter(r['decision'] for r in notes.values()),independently_verified=0,
         eligible_crossed_examples=Counter(r['kind'] for r in pairs),new_blind_packet=len(review))
(HERE/'context_review_summary.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(out)
