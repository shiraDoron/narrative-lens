"""Local LLM classification probe, with separate syntax-based extraction."""
import argparse, hashlib, json, sys
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from semantic_decomposition import serialize
from sklearn.metrics import accuracy_score, f1_score

from fixed_template_review import csv_rows


def scores(y, pred):
    return {"macro_f1": float(f1_score(y, pred, average="macro", labels=LABELS, zero_division=0)),
            "accuracy": float(accuracy_score(y, pred)), "n": len(y)}
from evidence_v2 import build,neutralized
NAME='Qwen/Qwen2.5-0.5B-Instruct'
REV='7ae557604adf67be50417f59c2c2f167def9a775'
SYSTEM="""Classify the intended dominant stance of the writer of this English political excerpt.
A = Left-wing frame, B = Right-wing frame. Infer from endorsed values or policy, not person names.
An attributed quotation can express a different stance than the author. Choose A or B."""
LABELS=['Left-wing','Right-wing']

def run(args):
    torch.set_num_threads(3)
    tok=AutoTokenizer.from_pretrained(NAME,revision=REV,local_files_only=True)
    clf=AutoModelForCausalLM.from_pretrained(NAME,revision=REV,local_files_only=True).eval()
    tok.padding_side='left'
    ids=[tok.encode(k,add_special_tokens=False) for k in ('A','B')]
    assert all(len(i)==1 for i in ids)
    # Inputs are explicitly prefiltered Train/Dev files supplied by the caller.
    cohort = {row["row_id"]: row for row in csv_rows(args.cohort)}
    rows = []
    seen = set()
    with args.corpus.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            rid, split = row["source_id"], row["split"]
            meta = cohort[rid]
            if split not in {"train", "val"} or split != meta["split"] or rid in seen:
                raise ValueError("Unexpected row in prefiltered Train/Dev input")
            seen.add(rid)
            rows.append({"id": rid, "author": meta["author"], "label": meta["narrative_name"],
                         "split": split, "text": {"Original": row["source"]}})
    if len(rows) != 139 or sum(r["split"] == "val" for r in rows) != 43:
        raise ValueError("Unexpected Train/Dev coverage")
    train=[r for r in rows if r['split']=='train']
    complete=[r for r in rows if r['split']=='val']
    dev=[r for a in sorted({r['author'] for r in complete}) for r in sorted(
        [q for q in complete if q['author']==a],key=lambda q:hashlib.sha256(('llm-pilot:'+q['id']).encode()).hexdigest())[:2]]
    assert len(dev)==8 and {r['label'] for r in dev}==set(LABELS)
    reps={r['text']:r['representation'] for r in map(json.loads,args.representations.read_text(encoding='utf-8').splitlines())}
    samples=[min((r for r in train if r['label']==label),key=lambda r:hashlib.sha256(('llm-demo:'+r['id']).encode()).hexdigest())
             for label in LABELS]
    demo='\n'.join(f"Example: {r['text']['Original']}\nLabel: {k}" for k,r in zip(('A','B'),samples))
    texts=[r['text']['Original'] for r in dev]
    sem=[serialize(reps[x]) for x in texts]
    masked=[neutralized(x,build(r['id'],x)) for r,x in zip(dev,texts)]
    arms={'zero_shot':(SYSTEM,texts),'few_shot':(SYSTEM+'\n'+demo,texts),
          'original_and_semantic':(SYSTEM,[x+'\nStructured heuristic evidence: '+y for x,y in zip(texts,sem)]),
          'semantic_only':(SYSTEM,sem),'neutralized':(SYSTEM,masked)}
    cache={}
    result={}
    traces={}
    for arm,(system,items) in arms.items():
        prompts=[tok.apply_chat_template([dict(role='system',content=system),dict(role='user',content=x)],
                        tokenize=False,add_generation_prompt=True) for x in items]
        misses=list(dict.fromkeys(p for p in prompts if p not in cache))
        for i in range(0,len(misses),6):
            batch=misses[i:i+6]
            tokenized=tok(batch,return_tensors='pt',padding=True)
            assert tokenized.input_ids.shape[1]<=1024
            with torch.inference_mode():
                logits=clf(**tokenized,logits_to_keep=1).logits[:,-1,[j[0] for j in ids]]
            cache.update(zip(batch,torch.softmax(logits,dim=-1)[:,1].tolist()))
        probs=[cache[p] for p in prompts]
        preds=[LABELS[int(p>=.5)] for p in probs]
        result[arm]=scores([r['label'] for r in dev],preds)
        traces[arm]=[dict(id=r['id'],p_right=p,pred=y) for r,p,y in zip(dev,probs,preds)]
        print(arm,result[arm],flush=True)
    manifest = {"experiment_id": "EXP-LLM-HISTORICAL-DEV-001", "model": NAME, "revision": REV,
                "data_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                (args.cohort, args.corpus, args.representations)},
                "config": {"threads": 3, "device": "cpu", "decision": "two-logit A/B softmax >= .5",
                           "sample": "two Dev rows per author by hashed ID; one Train demo per label"},
                "results": result, "changed_inputs": sum(a != b for a, b in zip(texts, masked))}
    args.out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if args.trace:
        args.trace.write_text(json.dumps(traces), encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for option in ("cohort", "corpus", "representations", "out"):
        cli.add_argument("--" + option, required=True, type=Path)
    cli.add_argument("--trace", type=Path)
    run(cli.parse_args())
