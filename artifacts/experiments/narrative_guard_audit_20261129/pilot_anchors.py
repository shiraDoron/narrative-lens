"""Small matched OPUS-MT pilot with sentence locking, span locking, and reranking."""
import difflib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'train200_calibration_20261129'))
from smoke_backtranslation import CASES, MODELS, translate, contains, torch
from transformers import MarianMTModel, MarianTokenizer

PATTERNS = (
    r'According to Dr\. [A-Z][a-z]+ [A-Z][a-z]+',
    r'\b(?:may|must|might|could)\b',
    r'\b(?:did not|does not|do not) \w+\b',
    r'"[^"]+"',
    r'\b\d+ (?:approvals|rejections)\b',
)


def protect(text):
    return sorted((m.start(), m.end()) for pattern in PATTERNS for m in re.finditer(pattern,text))


def edits(a, b):
    left, right = a.split(), b.split()
    return sum(max(j-i, m-k) for tag,i,j,k,m in difflib.SequenceMatcher(
        None,left,right,autojunk=False).get_opcodes() if tag!='equal')/max(1,len(left))


def run():
    torch.set_num_threads(min(4, torch.get_num_threads()))
    fragments = set()
    pieces = []
    for _, sentences, _ in CASES:
        first, second = sentences
        spans = protect(first)
        if not spans or any(end > start for (_,end),(start,_) in zip(spans,spans[1:])):
            raise ValueError('Expected nonoverlapping protected spans')
        cursor = 0
        parts = []
        for start,end in spans:
            parts.extend(((first[cursor:start], False), (first[start:end], True)))
            cursor = end
        parts.append((first[cursor:],False))
        pieces.append(parts)
        fragments.update((first,second))
        fragments.update(p.strip() for p, lock in parts if p.strip() and not lock)
    inputs = sorted(fragments)
    middle = translate(inputs,MODELS[0])
    repo, revision, safe = MODELS[1]
    tokenizer = MarianTokenizer.from_pretrained(repo,revision=revision,token=False,local_files_only=True)
    model = MarianMTModel.from_pretrained(repo,revision=revision,token=False,
                                           use_safetensors=safe,weights_only=True,local_files_only=True).eval()
    with torch.inference_mode():
        tokens = model.generate(**tokenizer(middle,return_tensors='pt',padding=True),
                                num_beams=4,num_return_sequences=3,max_new_tokens=96,do_sample=False)
    if tokens.shape[1]>=97:
        raise ValueError('Output may be truncated')
    candidates = tokenizer.batch_decode(tokens,skip_special_tokens=True)
    ranked = {text:candidates[i*3:i*3+3] for i,text in enumerate(inputs)}
    results = []
    for (case,sentences,expected),parts in zip(CASES,pieces):
        first,second = sentences
        original=' '.join(sentences)
        spans=[first[a:b] for a,b in protect(first)]
        variants={}
        for beam in range(3):
            # Preserve separators; do not translate boundary-only punctuation.
            mapped=[]
            for part,locked in parts:
                core=part.strip()
                if locked or not re.search(r'\w',core):
                    mapped.append(part)
                else:
                    direction=ranked[core][beam]
                    end_punct = re.search(r'[,.;:!?]+$', core)
                    direction = direction.rstrip(',.;:!?')+(end_punct.group() if end_punct else '')
                    mapped.append(part[:len(part)-len(part.lstrip())]+direction+part[len(part.rstrip()):])
            variants.setdefault('span_lock',[]).append([''.join(mapped),ranked[second][beam]])
            variants.setdefault('sentence_lock',[]).append([first,ranked[second][beam]])
            variants.setdefault('unconstrained',[]).append([ranked[first][beam],ranked[second][beam]])
        def candidate(sentences):
            text=' '.join(sentences)
            return dict(text=text, expected_anchor_retained=contains(text,expected),
                        protected_spans_retained=sum(contains(text,s) for s in spans),
                        edits=edits(original,text),
                        changed_sentences=sum(a!=b for a,b in zip(sentences,[first,second])))
        arms={arm:[candidate(words) for words in options] for arm,options in variants.items()}
        pool=arms['unconstrained']
        selected=max(range(len(pool)),key=lambda i:(pool[i]['protected_spans_retained'], pool[i]['edits']))
        results.append(dict(case=case,original=original,protected_spans=spans,expected_anchor=expected,
                            beams=arms,selected_unconstrained_index=selected))
    (HERE/'anchor_pilot.json').write_text(json.dumps(dict(models=MODELS,beam_count=4,
        scope='four synthetic development cases; exact string coverage is not semantic preservation',
        cases=results),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
