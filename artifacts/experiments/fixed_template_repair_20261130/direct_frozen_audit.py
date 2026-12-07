"""Apply frozen NLI, embedding and lexical checks to blinded pilot cards."""
import csv
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_guard_audit_20261129'))
from audit_guards import score

with (HERE/'assistant_qwen_blind.csv').open(encoding='utf-8-sig',newline='') as f:
    cards=list(csv.DictReader(f))
jobs=[dict(row_id=r['pair']+r['side'],condition='direct_pilot',original=r['source'],
           rewrite=r['rewrite'],truncated=False) for r in cards]
repairs=json.loads((HERE/'direct_repairs.json').read_text(encoding='utf-8-sig'))
jobs.extend(dict(row_id=r['pair']+'C',condition='direct_pilot',original=r['source'],
                 rewrite=repairs[r['pair']],truncated=False) for r in cards if r['side']=='A')
out=score(jobs)
(HERE/'direct_frozen_audit_v2.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
