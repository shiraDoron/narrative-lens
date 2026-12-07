"""Descriptive four-source predictions using Original-only training."""
import csv
import json
from repair import HERE,load_repaired
from run import load_features,model,SEEDS

rows,_=load_repaired()
index={r['id']:r for r in rows}
key=json.loads((HERE/'assistant_qwen_key.json').read_text())
repairs=json.loads((HERE/'direct_repairs.json').read_text(encoding='utf-8-sig'))
with (HERE/'assistant_qwen_blind.csv').open(encoding='utf-8-sig',newline='') as f:
    cards=list(csv.DictReader(f))
test_ids={x['source_id'] for x in key.values()}
feature,_=load_features()
records=[]
for pair,details in key.items():
    target=index[details['source_id']]
    label=target['label']
    texts={a:target['text'][a] for a in ('Original','Uniform','Soft','Strict')}
    texts.update({details[c['side']]:c['rewrite'] for c in cards if c['pair']==pair})
    texts['CodexRepair']=repairs[pair]
    narrative_train=[r for r in rows if r['author']!=target['author']]
    author_train=[r for r in rows if r['id'] not in test_ids]
    for seed in SEEDS:
        narrative=model('text',seed)
        narrative.fit([r['text']['Original'] for r in narrative_train],[r['label'] for r in narrative_train])
        author=model('style',seed)
        author.fit([feature(r['text']['Original']) for r in author_train],[r['author'] for r in author_train])
        for arm,text in texts.items():
            records.append(dict(pair=pair,arm=arm,seed=seed,narrative_correct=narrative.predict([text])[0]==label,
                author_correct=author.predict([feature(text)])[0]==target['author']))
(HERE/'direct_classifiers.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
