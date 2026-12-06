"""Export label-free masks to the private handoff and check span integrity."""
import json,sys
from pathlib import Path
from evidence_v2 import build,token_roles,gate_candidates
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from semantic import OLD
corpus=[r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split'] in ('train','val')]
out=[]
for r in corpus:
    for variant,key in [('Original','source'),('FewShot','rewrite')]:
        text=r[key]
        mask=build(r['source_id'],text)
        tokens=token_roles(text,mask)
        assert all(0<=t['span'][0]<t['span'][1]<=len(text) for t in tokens)
        assert all(0<=a<b<=len(text) for a,b in mask['protected'])
        assert gate_candidates(mask,mask['suspect'])['abstain']==mask['abstain']
        out.append(dict(**mask,variant=variant,tokens=tokens))
assert len(out)==278
(HERE/'local'/'model1_masks.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in out),encoding='utf-8')
(HERE/'mask_export_summary.json').write_text(json.dumps(dict(n=len(out),original=sum(r['variant']=='Original' for r in out),
    safe_edits=sum(not r['abstain'] for r in out),abstentions=sum(r['abstain'] for r in out)),indent=2),encoding='utf-8')
