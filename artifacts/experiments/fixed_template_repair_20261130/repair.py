"""Conservative narrative reconciliation and alternative claim-list extraction."""
import hashlib
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
OLD=EXP/'fixed_template_20261130'
sys.path.insert(0,str(OLD))
from evaluate import load,read_records
from extract import FIELDS

ARMS=('Original','Uniform','Soft','Strict','SoftRevised','Iterative','ClaimList')
NEW=ARMS[-3:]
MAX_REPAIRS=2
SOURCE=OLD/'corpus.jsonl'
OLD_QC=OLD/'quality_train18.json'
WORD=re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
LINK=re.compile(r'\b(?:because|therefore|caused|led to|as a result)\b',re.I)


def canon(text):
    return ' '.join(x.casefold() for x in WORD.findall(text))


def normalize(text):
    # Do not change lexical content, quotation punctuation, or claim force.
    return ' '.join(text.split()).translate(str.maketrans({'’':"'",'‘':"'",'“':'"','”':'"'}))


def units(text):
    # Semicolons and clauses remain attached. Preserve quoted surface spans.
    text=normalize(text)
    return [u.strip() for u in re.split(
        r'(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bSt\.)(?<=[.!?])\s+(?=[A-Z“"0-9])',text)
        if u.strip()]


def contains(parent,child):
    return f' {canon(child)} ' in f' {canon(parent)} '


def unique(values):
    found={}
    for value in values:
        if value and canon(value):
            found.setdefault(canon(value),normalize(value))
    return list(found.values())


def soft_revised(fields):
    ordered=('claim','position','support','responsibility','cause','qualifications',
             'framing','values','legitimacy','conclusion','priority','topic','actors')
    contents=unique(fields[k] for k in ordered)
    return ' '.join(f'{x.rstrip(".!?")}{x[-1] if x[-1] in ".!?" else "."}' for x in contents)


def claim_list(original):
    return [dict(order=i+1,text=s,explicit_causal_marker=bool(LINK.search(s)))
            for i,s in enumerate(units(original))]


def render_claims(claims):
    # Number neither claims nor optional relations in the visible text.
    return ' '.join(claim['text'] for claim in claims)


def repair(original,fields):
    source=claim_list(original)
    evidence=[r['text'] for r in source]
    draft=unique(fields[k] for k in FIELDS)
    supported=[v for v in draft if any(contains(s,v) for s in evidence)]
    history=[]
    for attempt in range(1,MAX_REPAIRS+1):
        missing=[i for i,s in enumerate(evidence) if not any(contains(v,s) for v in supported)]
        history.append(dict(attempt=attempt,uncovered_unit_indexes=missing,
                            unmatched_extracted_fields=len(draft)-len(supported) if attempt==1 else 0))
        if not missing:
            break
        # Recover the authoritative source unit. Use the evidence order to preserve salience.
        supported=[next((v for v in supported if canon(v)==canon(s)),s) for s in evidence]
    output=[]
    for s in evidence:
        v=next((v for v in supported if canon(v)==canon(s)),s)
        output.append(v)
    return ' '.join(output),history


def load_repaired():
    items,audit=load()
    records=read_records(SOURCE,items)
    if {r['id'] for r in items}!=set(records):
        raise ValueError('Expected all 209 exact historical sources')
    items=[r for r in items if r['split']=='train']
    for r in items:
        original=r['text']['Original']
        fields=r['slots']
        claims=claim_list(original)
        repaired,history=repair(original,fields)
        r['text'].update(SoftRevised=soft_revised(fields) or original,
                         Iterative=repaired,ClaimList=render_claims(claims))
        r['trace']=dict(claims=claims,history=history,
            source_coverage={a:sum(contains(r['text'][a],c['text']) for c in claims)
                             for a in (*NEW,'Soft','Strict')})
    return items,audit


def digest(identifier):
    return hashlib.sha256(f'fixed-template-repair-20261130:{identifier}'.encode()).hexdigest()


def quality_samples(items):
    dev={r['id'] for r in json.loads(OLD_QC.read_text(encoding='utf-8'))['sources']}
    train=[r for r in items if r['split']=='train']
    assessment=[r for author in sorted({r['author'] for r in train})
                for r in sorted([x for x in train if x['author']==author and x['id'] not in dev],
                                key=lambda x:digest(x['id']))[:2]]
    return [r for r in train if r['id'] in dev],assessment


if __name__=='__main__':
    repaired,_=load_repaired()
    output=HERE/'representations.jsonl'
    with output.open('w',encoding='utf-8') as stream:
        for r in repaired:
            row=dict(id=r['id'],variants={a:r['text'][a] for a in NEW},**r['trace'])
            stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    print(f'Generated {len(repaired)*len(NEW)} revised representations from {len(repaired)} sources.')
