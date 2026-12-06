"""Blind extraction and deterministic rendering of three house templates."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from time import perf_counter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'uniform_style_20261130'))
from run import load

MODEL='Qwen/Qwen2.5-0.5B-Instruct'
REV='7ae557604adf67be50417f59c2c2f167def9a775'
FIELDS=('topic','claim','position','support','values','actors','responsibility','cause',
        'framing','legitimacy','qualifications','conclusion','priority')
CODES='T C P S V A R K F L Q E I'.split()
PROMPT="""Extract from the English passage only. Use exactly thirteen lines with these codes and a colon.
T topic; C central claim; P author's position; S additional claims; V values; A actors; R who is responsible and for what; K causal links; F framing; L legitimacy judgments; Q qualifications; E conclusion; I claims in priority order.
Use short literal phrases, no complete copied source sentences. Preserve hedges, polarity, actor roles and strength. Never infer missing information. Use - for unavailable. No preface. Format:
T:
C:
P:
S:
V:
A:
R:
K:
F:
L:
Q:
E:
I:"""
WORDS=re.compile(r"\b[\w’'-]+\b",re.UNICODE)
PREFIXES=('The text addresses','The central claim is that','The position expressed is that',
          'The supporting claims are','The values invoked are','The actors mentioned are',
          'The stated assignment of responsibility is','The stated causal account is',
          'The framing is','The legitimacy judgment is','The qualifications are',
          'The conclusion is','The priority of the claims is')


def parse(output,original):
    data={f:None for f in FIELDS}
    problems=[]
    seen=set()
    original_sentences={tuple(WORDS.findall(s.casefold())) for s in re.split(r'[.!?]+',original)
                        if len(WORDS.findall(s))>=5}
    for line in output.splitlines():
        match=re.match(r'^\s*([TCPSVARKFLQEI])\s*:\s*(.*?)\s*$',line)
        if not match:
            continue
        code,value=match.groups()
        key=FIELDS[CODES.index(code)]
        if key in seen:
            problems.append('duplicate:'+key)
            continue
        seen.add(key)
        value=value.strip(' \t.;')
        if value.casefold() in ('','-','n/a','none','not stated','not applicable','unavailable'):
            continue
        tokens=tuple(WORDS.findall(value.casefold()))
        if any(tokens[i:i+len(sentence)]==sentence for sentence in original_sentences
               for i in range(len(tokens)-len(sentence)+1)):
            problems.append('copied_sentence:'+key)
            continue
        data[key]=value
    return data,problems,len(seen)


def clean(value):
    return re.sub(r'\s+',' ',value).strip(' .;!?')


def strict(value,ultra=False):
    # Normalize outside quoted material. Keep negation and modality explicit.
    value=clean(value).translate(str.maketrans({'’':"'",'‘':"'",'“':'"','”':'"','—':' - ','–':' - '}))
    parts=re.split(r'("[^"]*")',value)
    contractions={"can't":"cannot","won't":"will not","didn't":"did not","doesn't":"does not",
                  "don't":"do not","isn't":"is not","aren't":"are not","wasn't":"was not",
                  "weren't":"were not","couldn't":"could not","wouldn't":"would not"}
    for i in range(0,len(parts),2):
        for matching,replacement in contractions.items():
            parts[i]=re.sub(r'\b'+re.escape(matching)+r'\b',replacement,parts[i])
        if ultra:
            parts[i]=re.sub(r'[;]+',',',parts[i])
    value=''.join(parts)
    return re.sub(r'\s+',' ',value)


def render(data):
    soft=[]
    rigid=[]
    minimal=[]
    for field,prefix in zip(FIELDS,PREFIXES):
        value=data[field]
        soft.append(f'{prefix} {clean(value)}.' if value else f'{field.capitalize()} is unspecified.')
        rigid.append(f'The {field} field contains {strict(value)}.' if value else
                     f'The {field} field contains no explicit entry.')
        minimal.append(f'{field.capitalize()}: {strict(value,True) if value else "unspecified"}.')
    def blocks(parts):
        return '\n\n'.join(' '.join(parts[a:b]) for a,b in ((0,4),(4,9),(9,13)))
    return {'Soft':blocks(soft),'Strict':blocks(rigid),'Ultra':blocks(minimal)}


def run(dest,batch,limit,int8=False):
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer

    torch.set_num_threads(min(6,torch.get_num_threads()))
    items,_=load()
    items.sort(key=lambda r:({'train':0,'val':1,'test':2}[r['split']],r['id']))
    if limit:
        items=[r for r in items if r['split']=='train'][:limit]
    tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REV,local_files_only=True)
    tokenizer.padding_side='left'
    model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REV,local_files_only=True,
                                             use_safetensors=True).eval()
    if int8:
        model=torch.ao.quantization.quantize_dynamic(model,{torch.nn.Linear},
                                                      dtype=torch.qint8,inplace=True)
    with dest.open('x',encoding='utf-8') as stream:
        for offset in range(0,len(items),batch):
            group=items[offset:offset+batch]
            prompts=[tokenizer.apply_chat_template(
                [{'role':'system','content':PROMPT},{'role':'user','content':r['text']['Original']}],
                tokenize=False,add_generation_prompt=True) for r in group]
            inputs=tokenizer(prompts,padding=True,return_tensors='pt')
            start=perf_counter()
            with torch.inference_mode():
                tokens=model.generate(**inputs,do_sample=False,max_new_tokens=224,
                                      pad_token_id=tokenizer.pad_token_id)
            continuations=tokens[:,inputs.input_ids.shape[1]:]
            outputs=tokenizer.batch_decode(continuations,skip_special_tokens=True)
            for r,output in zip(group,outputs):
                original=r['text']['Original']
                data,problems,seen=parse(output,original)
                payload=dict(id=r['id'],source_sha256=hashlib.sha256(original.encode()).hexdigest(),
                             fields=data,raw=output,flags=problems,codes_seen=seen,
                             truncation_suspected=seen<13,templates=render(data))
                stream.write(json.dumps(payload,ensure_ascii=False)+'\n')
            stream.flush()
            print(f'{min(offset+batch,len(items))}/{len(items)} extractions; batch {perf_counter()-start:.1f}s',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path)
    cli.add_argument('--batch',type=int,default=12)
    cli.add_argument('--limit',type=int,default=0)
    cli.add_argument('--int8',action='store_true')
    args=cli.parse_args()
    run(args.output,args.batch,args.limit,args.int8)
