import json
from repair import load_repaired,quality_samples
rows,_=load_repaired()
dev,held=quality_samples(rows)
old={json.loads(l)['id'] for l in ( __import__('pathlib').Path('model_repair.jsonl')).read_text(encoding='utf-8').splitlines()}
new=held[:16]
for i,r in enumerate(new,1):
 print(i,r['id'],r['text']['Original'])
