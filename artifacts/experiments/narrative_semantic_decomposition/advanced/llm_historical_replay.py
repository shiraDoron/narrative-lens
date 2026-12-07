"""Local LLM classification probe, with separate syntax-based extraction."""
import argparse, hashlib, json, sys
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from semantic_decomposition import representation, serialize
from sklearn.metrics import accuracy_score, f1_score

from prepare_replay_split import EXPECTED, sha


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

def load_split(path, split, manifest):
    if sha(path) != manifest["split_sha256"][split]:
        raise ValueError(f"{split} fingerprint does not match the split manifest")
    rows = []
    seen = set()
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            rid = row["id"]
            if row["split"] != split or rid in seen or not row["original"]:
                raise ValueError(f"Unexpected row in physically separate {split} input")
            seen.add(rid)
            rows.append({"id": rid, "author": row["author"], "label": row["label"],
                         "split": split, "text": {"Original": row["original"]}})
    if len(rows) != manifest["counts"][split]:
        raise ValueError(f"Unexpected {split} coverage")
    return rows


def run(args):
    if args.out.exists() or (args.trace and args.trace.exists()):
        raise FileExistsError("Refusing to overwrite replay output")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if manifest["source_sha256"] != EXPECTED or manifest["counts"] != {"train": 96, "val": 43}:
        raise ValueError("Unrecognized split provenance")
    if args.train.resolve() == args.dev.resolve():
        raise ValueError("Train and Dev must be separate files")
    train = load_split(args.train, "train", manifest)
    complete = load_split(args.dev, "val", manifest)
    if {r["id"] for r in train} & {r["id"] for r in complete}:
        raise ValueError("Train and Dev source IDs overlap")
    dev=[r for a in sorted({r['author'] for r in complete}) for r in sorted(
        [q for q in complete if q['author']==a],key=lambda q:hashlib.sha256(('llm-pilot:'+q['id']).encode()).hexdigest())[:2]]
    assert len(dev)==8 and {r['label'] for r in dev}==set(LABELS)
    samples=[min((r for r in train if r['label']==label),key=lambda r:hashlib.sha256(('llm-demo:'+r['id']).encode()).hexdigest())
             for label in LABELS]
    demo='\n'.join(f"Example: {r['text']['Original']}\nLabel: {k}" for k,r in zip(('A','B'),samples))
    texts=[r['text']['Original'] for r in dev]
    import spacy
    torch.set_num_threads(3)
    nlp = spacy.load("en_core_web_trf", exclude=["ner"])
    if nlp.meta["version"] != "3.8.0":
        raise ValueError("Historical parser version 3.8.0 is required")
    sem = [serialize(representation(text, doc)) for text, doc in
           zip(texts, nlp.pipe(texts, batch_size=8), strict=True)]
    del nlp
    tok=AutoTokenizer.from_pretrained(NAME,revision=REV,local_files_only=True)
    clf=AutoModelForCausalLM.from_pretrained(NAME,revision=REV,local_files_only=True).eval()
    tok.padding_side='left'
    ids=[tok.encode(k,add_special_tokens=False) for k in ('A','B')]
    assert all(len(i)==1 for i in ids)
    masked=[neutralized(x,build(r['id'],x)) for r,x in zip(dev,texts)]
    arms={'zero_shot':(SYSTEM,texts),'few_shot':(SYSTEM+'\n'+demo,texts),
          'original_and_semantic':(SYSTEM,[x+'\nStructured heuristic evidence: '+y for x,y in zip(texts,sem)]),
          'semantic_only':(SYSTEM,sem),'neutralized':(SYSTEM,masked)}
    cache={}
    result={}
    traces={}
    result_manifest = {"experiment_id": "EXP-LLM-HISTORICAL-DEV-001", "model": NAME, "revision": REV,
                "data_sha256": {p.name: sha(p) for p in (args.train, args.dev, args.manifest)},
                "config": {"threads": 3, "device": "cpu", "decision": "two-logit A/B softmax >= .5",
                           "sample": "two Dev rows per author by hashed ID; one Train demo per label",
                           "representation": "fresh 3.8.0 parser, no historical cache"},
                "results": result, "changed_inputs": sum(a != b for a, b in zip(texts, masked)),
                "status": "partial",
                "limitation": "Fresh representation equality to the historical cache is unverified."}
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
        result_manifest["status"] = "complete" if len(result) == len(arms) else "partial"
        args.out.write_text(json.dumps(result_manifest, indent=2) + "\n", encoding="utf-8")
        print(arm,result[arm],flush=True)
    if args.trace:
        args.trace.write_text(json.dumps(traces), encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for option in ("train", "dev", "manifest", "out"):
        cli.add_argument("--" + option, required=True, type=Path)
    cli.add_argument("--trace", type=Path)
    run(cli.parse_args())
