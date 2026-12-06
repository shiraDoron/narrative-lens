"""Compare prior Controlled pilot only on its eight matching Train excerpts."""
import json,sys
from semantic import HERE,OLD,scores
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import HERE as NOISE
pred=json.loads((HERE/'local'/'semantic_predictions.json').read_text())
matched=json.loads((NOISE/'local'/'noise'/'matched_controlled.json').read_text())
key=json.loads((OLD/'direct20_source_map.json').read_text())
ids={key[p] for p in ('D01','D02','D03','D04','D06','D09','D12','D15')}
out={}
for model in ('Original','FewShot','Semantic','Original+Semantic','FewShot+Semantic'):
    rows=[r for r in pred['train_loao/'+model] if r['id'] in ids]
    assert len(rows)==8
    out[model]=scores([r['label'] for r in rows],[r['pred'] for r in rows])
out.update({k+' on frozen Original classifier':{y:v[y] for y in ('macro_f1','accuracy','n')}
            for k,v in matched.items() if k!='Original'})
(HERE/'matched_controlled_comparison.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(out)
