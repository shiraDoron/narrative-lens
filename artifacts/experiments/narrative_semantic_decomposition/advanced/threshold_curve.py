"""Development threshold sensitivity, descriptive only."""
import json
from pathlib import Path
import numpy as np
from sklearn.metrics import f1_score
HERE=Path(__file__).resolve().parent
rows=json.loads((HERE/'local'/'gain_cases.json').read_text())
y=[r['label'] for r in rows]
out={}
for key in ('few','semantic'):
    p=np.array([r[key] for r in rows])
    cutoffs=np.r_[0.,np.unique(p),1.]
    points=[dict(cutoff=float(t),score=float(f1_score(y,np.where(p>=t,'Right-wing','Left-wing'),average='macro')))
            for t in cutoffs]
    out[key]=dict(observed_ceiling=max(r['score'] for r in points),points=points)
(HERE/'threshold_curve.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print({k:v['observed_ceiling'] for k,v in out.items()})
