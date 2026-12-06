"""Sanity checks for the blind AI label prompt and constrained decoder."""
from concurrent.futures import ThreadPoolExecutor
import json
from label100 import assess,HERE
CASES=[
 ('L_clear','I support expanding public healthcare so that everyone can get treatment regardless of income, because equal access is a basic right.','L'),
 ('R_clear','I oppose expanding government healthcare and favor private competition and lower taxes because limited government and free enterprise should guide public policy.','R'),
 ('U_quote','The report says a speaker called for higher taxes. The author did not state an opinion.','U'),
 ('U_neutral','The meeting began at noon and was adjourned after the minutes were approved.','U'),
]
def run():
    with ThreadPoolExecutor(max_workers=2) as pool:
        out=list(pool.map(assess,[dict(id=i,sentences=[s]) for i,s,_ in CASES]))
    result=[dict(id=r['id'],predicted=r['label'],expected=want) for r,(_,_,want) in zip(out,CASES)]
    (HERE/'external_label_controls.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(result)
if __name__=='__main__':
    run()
