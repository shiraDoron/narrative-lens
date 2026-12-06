"""Join the private text audit with evidence spans and structured representations."""
import csv,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
w=HERE/'local'
d=json.loads((w/'mechanisms.json').read_text(encoding='utf-8'))
with (w/'ownership_review.tsv').open(encoding='utf-8-sig',newline='') as f:
    notes={r['id']:r for r in csv.DictReader(f,delimiter='\t')}
reps={r['text']:r['representation'] for r in map(json.loads,(w/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
for r in d:
    r['manual_ownership_review']=notes.get(r['id'])
    r['machine_semantic_decomposition']=reps[r['text']]
    r['p_right_before']=1/(1+__import__('math').exp(-r['original_logit']))
    r['p_right_after_training']=1/(1+__import__('math').exp(-r['fewshot_training_logit']))
(w/'case_review.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
