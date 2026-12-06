"""Independent AI review of the supplementary ten excerpts, using the local evaluator."""
from concurrent.futures import ThreadPoolExecutor
import json
from label100 import HERE,assess,request
from select100 import SENT
work=HERE/'local'
rows=[json.loads(x) for x in (work/'supplementary_blind.jsonl').read_text(encoding='utf-8').splitlines()]
request('/health',timeout=3)
with ThreadPoolExecutor(max_workers=2) as pool,(work/'supplementary_ai.jsonl').open('w',encoding='utf-8') as f:
    for row in pool.map(assess,[dict(id=r['review_id'],sentences=SENT.split(' '.join(r['text'].split()))) for r in rows]):
        f.write(json.dumps(row,ensure_ascii=False)+'\n')
        f.flush()
