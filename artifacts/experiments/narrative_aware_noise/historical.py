"""Compare the four historical prediction directions without scoring historical Test."""
from collections import Counter
import gzip,json
from noise import HERE,OLD,SEEDS

out={}
for name,file,path in (('train_loao','fs96_results','/text'),('development','fs209_results','/val/text')):
    with gzip.open(OLD/file/'predictions.json.gz','rt',encoding='utf-8') as f:
        traces=json.load(f)[path]
    index={(r['train'],r['test'],r['id']):r for r in traces if r['seed']==SEEDS[0]}
    base={r['id']:r for r in traces if r['seed']==SEEDS[0] and (r['train'],r['test'])==('Original','Original')}
    out[name]={}
    for a,b in (('Original','Original'),('Original','FewShot'),('FewShot','Original'),('FewShot','FewShot')):
        counts=Counter()
        for rid,r in base.items():
            p=index[a,b,rid]
            assert p['actual']==r['actual']
            before=r['actual']==r['predicted']
            after=p['actual']==p['predicted']
            counts['fixed' if after and not before else 'harmed' if before and not after else 'stable_correct' if after else 'stable_error']+=1
        out[name][a+'/'+b]=dict(counts)
(HERE/'historical_transitions.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
