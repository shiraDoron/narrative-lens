"""Matched narrative evidence, author-voice claims, and lead controls."""
import json
import re
from semantic import HERE, OLD, SEEDS, load, model, scores, serialize
from semantic_decomposition import evidence_contract
SENT=re.compile(r'(?<=[.!?])\s+')


def evidence(text, rep, author_only=False):
    ranges=sorted(tuple(c['span']) for c in rep['claims']
                   if not author_only or c['owner_role']=='author_voice_candidate')
    merged=[]
    for a,b in ranges:
        if merged and a<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(merged[-1][1],b))
        else:
            merged.append((a,b))
    return ' '.join(text[a:b] for a,b in merged)


def lead(text,budget):
    s=SENT.split(text)
    options=[' '.join(s[:i]) for i in range(1,len(s)+1)]
    return min(options,key=lambda x:abs(len(x.split())-budget))


def run():
    corpus={r['source_id']:r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
    reps={r['text']:evidence_contract(r['representation']) for r in map(json.loads,(HERE/'local'/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
    rows=[r for r in load()[0] if r['split'] in ('train','val')]
    for r in rows:
        src=corpus[r['id']]['source']
        few=corpus[r['id']]['rewrite']
        r.update(Original=src,Semantic=serialize(reps[src]),
                 OriginalSemantic=src+' '+serialize(reps[src]),FewShotSemantic=few+' '+serialize(reps[few]))
        r['Evidence']=evidence(src,reps[src])
        r['AuthorClaims']=evidence(src,reps[src],True)
        r['Lead']=lead(src,len(r['Evidence'].split()))
    train=[r for r in rows if r['split']=='train']
    dev=[r for r in rows if r['split']=='val']
    authors=sorted({r['author'] for r in train})
    folds=[([r for r in train if r['author']!=a],[r for r in train if r['author']==a]) for a in authors]
    result={}
    for name,groups in [('train_loao',folds),('development',[(train,dev)])]:
        result[name]={}
        for arm in ('Original','Semantic','AuthorClaims','OriginalSemantic','FewShotSemantic','Evidence','Lead'):
            pred=[]
            y=[]
            for fit,assess in groups:
                clf=model('text',SEEDS[0]).fit([r[arm] or 'empty_extraction' for r in fit],[r['label'] for r in fit])
                pred.extend(clf.predict([r[arm] or 'empty_extraction' for r in assess]))
                y.extend(r['label'] for r in assess)
            result[name][arm]=scores(y,pred)
    payload=dict(scores=result,average_words={a:sum(len(r[a].split()) for r in rows)/len(rows)
                 for a in ('Original','AuthorClaims','Evidence','Lead')},
                 author_claims_empty=sum(not r['AuthorClaims'] for r in rows))
    (HERE/'v2_controls.json').write_text(json.dumps(payload,indent=2),encoding='utf-8')

if __name__=='__main__':
    run()
