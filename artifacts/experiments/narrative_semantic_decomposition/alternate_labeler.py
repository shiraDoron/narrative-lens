"""Alternative local evaluator: four next-token scores and balanced controls."""
from collections import Counter
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
NAME='Qwen/Qwen2.5-0.5B-Instruct'
SYSTEM="""Classify the author stance toward a political policy or value. Labels: L progressive public protection or equal rights; R conservative market, tradition, limited government or order; A political but direction ambiguous; U no stated stance or just reported speech. Do not infer from names. Return the letter only.
Example: I want universal publicly funded clinics to protect equal access. -> L
Example: I support lower taxes and private enterprise instead of expanding government. -> R
Example: Politicians on both sides may have good arguments; I cannot tell. -> A
Example: The legislature met at 2 p.m. -> U"""
CONTROL=[
 ("I favor broader public benefits and think all families deserve access regardless of income.",'L'),
 ("I support equal civil rights for LGBTQ couples and oppose discrimination.",'L'),
 ("I favor cutting taxes and transferring the service to competitive private businesses because government should be smaller.",'R'),
 ("I support stronger border enforcement and oppose opening the border because law and order must come first.",'R'),
 ("The minister mentioned the budget in a meeting; the passage does not discuss its merits.",'U'),
 ("The study neither endorses nor opposes the plan; it records what several people said.",'U'),
]

def run():
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    torch.set_num_threads(3)
    revision='7ae557604adf67be50417f59c2c2f167def9a775'
    tok=AutoTokenizer.from_pretrained(NAME,revision=revision,local_files_only=True)
    mod=AutoModelForCausalLM.from_pretrained(NAME,revision=revision,local_files_only=True).eval()
    tok.padding_side='left'
    labels='LRAU'
    ids=[tok.encode(c,add_special_tokens=False) for c in labels]
    assert all(len(i)==1 for i in ids)
    def infer(batch):
        p=[tok.apply_chat_template([dict(role='system',content=SYSTEM),dict(role='user',content=text)],
            tokenize=False,add_generation_prompt=True) for text in batch]
        x=tok(p,return_tensors='pt',padding=True,truncation=True,max_length=512)
        with torch.inference_mode():
            logits=mod(**x).logits[:,-1,[i[0] for i in ids]]
        return [labels[i] for i in logits.argmax(-1).tolist()]
    c=infer([t for t,_ in CONTROL])
    records=[dict(expected=y,predicted=p) for (_,y),p in zip(CONTROL,c)]
    out=dict(model=NAME,revision=revision,controls=records,passed=all(r['expected']==r['predicted'] for r in records))
    if out['passed']:
        data=[json.loads(l) for l in (HERE/'local'/'external100_blind.jsonl').read_text(encoding='utf-8').splitlines()]
        pred=[]
        for i in range(0,len(data),8):
            pred.extend(infer([r['text'] for r in data[i:i+8]]))
        out['counts']=Counter(pred)
        (HERE/'local'/'alternate_predictions.json').write_text(json.dumps(dict(zip((r['id'] for r in data),pred))),encoding='utf-8')
    (HERE/'alternate_label_controls.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(out)

if __name__=='__main__':
    run()
