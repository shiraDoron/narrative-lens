"""Supplementary full-body evidence-window selection independent of predictions."""
from collections import Counter
import json,random,re
from select100 import HERE,INPUT,LOCAL
EVAL=re.compile(r"\b(?:should|must|ought|wrong|unjust|unfair|dangerous|rights?|freedom|unconstitutional|justified|responsibility)\b",re.I)
POLICY=re.compile(r"\b(?:law|lawmakers|immigration|tax|court|regulation|congress|election|discrimination|government|state|policy|schools?|police|voters?)\b",re.I)

def main():
    pool=[json.loads(r) for r in INPUT.read_text(encoding='utf-8').splitlines()]
    output=[]
    for r in pool:
        body=r['body']
        paras=list(re.finditer(r'\S.*?(?=\n\n|\Z)',body,re.S))
        hit=None
        for i in range(len(paras)):
            for j in (i+1,i+2):
                if j>=len(paras):
                    continue
                a,b=paras[i].start(),paras[j].end()
                window=body[a:b]
                if 55<=len(window.split())<=145 and EVAL.search(window) and POLICY.search(window):
                    hit=(a,b,window)
                    break
            if hit:
                break
        if hit:
            a,b,t=hit
            output.append(dict(id=r['id'],author=r['author'],url=r['url'],start=a,end=b,text=t))
    rng=random.Random(1207)
    batch=[r for a in sorted({r['author'] for r in output}) for r in rng.sample([r for r in output if r['author']==a],2)]
    rng.shuffle(batch)
    for i,r in enumerate(batch,1):
        r['review_id']=f'E{i:02}'
    (LOCAL/'supplementary_windows.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in output),encoding='utf-8')
    (LOCAL/'supplementary_blind.jsonl').write_text(''.join(json.dumps({k:r[k] for k in ('review_id','text')},ensure_ascii=False)+'\n' for r in batch),encoding='utf-8')
    (LOCAL/'supplementary_batch_map.json').write_text(json.dumps({r['review_id']:r['id'] for r in batch}),encoding='utf-8')
    (LOCAL/'supplementary_selection_by_author.json').write_text(
        json.dumps(Counter(r['author'] for r in output),indent=2),encoding='utf-8')
    (HERE/'supplementary_selection.json').write_text(
        json.dumps(dict(n=100,selected=len(output),pilot=len(batch)),indent=2),encoding='utf-8')

if __name__=='__main__':
    main()
