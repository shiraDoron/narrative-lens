"""Targeted ideological-term occlusion, classified by literal quote context."""
from collections import defaultdict
import json,re,sys
from pathlib import Path
import joblib,numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import HERE as NOISE,SEEDS
TERMS=re.compile(r'\b(?:maga|democrats?|democratic|republicans?|trump|biden|socialists?|socialism|conservatives?|liberals?|leftist|progressives?|antifa|lawfare|right-wing|left-wing)\b',re.I)
QUOTE=re.compile(r'"[^"]+"|“[^”]+”')
work=HERE/'local'
rows=json.loads((work/'case_review.json').read_text(encoding='utf-8'))
clf=joblib.load(NOISE/'local'/'models'/f'Original-{SEEDS[0]}.joblib')
aggregates=defaultdict(list)
for r in rows:
    text=r['text']
    spans=[m.span() for m in QUOTE.finditer(text)]
    roles={}
    for token in TERMS.finditer(text):
        role='quoted' if any(a<=token.start()<b for a,b in spans) else 'outside_quote'
        x=text[:token.start()]+text[token.end():]
        delta=float(clf.decision_function([x])[0])-r['original_logit']
        if role not in roles or abs(delta)>abs(roles[role]['delta_logit']):
            roles[role]=dict(token=token.group(),span=token.span(),delta_logit=delta,
                flipped=(r['original_logit']>=0)!=(r['original_logit']+delta>=0))
    r['max_political_cue_occlusion']=roles
    tag='scope13' if r['manual_ownership_review'] else 'other_error' if r['label']!=r['predicted'] else 'correct'
    for role,x in roles.items():
        aggregates[tag,role].append(x)
out={f'{tag}/{role}':dict(n=len(xs),mean_abs_delta=float(np.mean([abs(x['delta_logit']) for x in xs])),
                         flips=sum(x['flipped'] for x in xs)) for (tag,role),xs in aggregates.items()}
(HERE/'political_occlusion_results.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
(work/'case_review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
