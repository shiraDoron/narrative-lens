"""Export every kept rewrite version, with the key stored separately."""
import csv,json,random
from pathlib import Path

HERE=Path(__file__).resolve().parent
key=json.loads((HERE/'model2_key.json').read_text())
with (HERE/'model2_blind.csv').open(encoding='utf-8-sig',newline='') as f:
    final=list(csv.DictReader(f))
originals={}
entries=[]
for row in final:
    pid,arm=key[row['review_id']]
    originals[pid]=row['source']
    if arm in ('Original','FewShot'):
        entries.append((pid,arm,0,row['source'],row['candidate']))
with (HERE/'rewrites.tsv').open(encoding='utf-8-sig',newline='') as f:
    entries.extend((pid,a,int(v),originals[pid],c) for pid,a,v,c in csv.reader(f,delimiter='\t'))
assert len(entries)==62 and len({x[:3] for x in entries})==62
random.Random(761).shuffle(entries)
with (HERE/'model2_all_versions_blind.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(('review_id','source','candidate'))
    writer.writerows((f'V{i:03}',s,c) for i,(_,_,_,s,c) in enumerate(entries,1))
(HERE/'all_versions_key.json').write_text(json.dumps({f'V{i:03}':x[:3] for i,x in enumerate(entries,1)},indent=2),encoding='utf-8')
