"""Run the proposed Train-only LOAO experiment from a human-approved frozen input."""
import argparse
import csv
import json
from pathlib import Path
import sys

from prepare_main import BANK, HERE, digest, plan, rows

ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'src'),str(HERE.parent/'main_training_runtime_20261110')]
from narrative_lens.data.text_dedup import NEAR_DUP_THRESHOLD, get_shingles, jaccard
from trainer import load_backend, encoder_identity, encode_texts, train_head
from contract import LABELS

ARMS={'original':('Original',),'single':('Single',),'selected':('Selected',),
      'original_plus_single':('Original','Single'),'original_plus_selected':('Original','Selected')}
REWRITE_FIELDS={'ID','source_sha256','single','selected','single_human_qc','selected_human_qc','reviewer_id'}
CONTRASTS=(('selected','single'),('original_plus_selected','original_plus_single'))


def assemble(merge_run,selection,rewrites,freeze):
    prepared=plan(merge_run,selection)
    approval=json.loads(freeze.read_text(encoding='utf-8'))
    expected={k:digest(p) for k,p in dict(selection=selection,rewrites=rewrites,
              merge_manifest=merge_run/'RUN_MANIFEST.json',protocol=HERE/'PROTOCOL_HE.md').items()}
    if approval.get('inputs_sha256')!=expected or not approval.get('approved_by','').strip():
        raise ValueError('Expected coordinator approval bound to the exact inputs')
    bank={r['ID']:r for r in rows(BANK)}
    with rewrites.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        journal=list(reader)
        if set(reader.fieldnames or ())!=REWRITE_FIELDS:
            raise ValueError('Malformed rewrite journal')
    if len(journal)!=len(prepared['labels']) or {r['ID'] for r in journal}!=prepared['labels'].keys():
        raise ValueError('Each selected source needs exactly one rewrite-attempt record')
    sources={}
    for row in journal:
        r=bank[row['ID']]
        if (row['source_sha256']!=r['source_sha256'] or not row['reviewer_id'].strip()
                or any(row[f'{arm}_human_qc'] not in ('Pass','Fail','No output') for arm in ('single','selected'))):
            raise ValueError('Each attempt needs matching identity and explicit human QC')
        both=all(row[f'{a}_human_qc']=='Pass' for a in ('single','selected'))
        if any(row[f'{a}_human_qc']=='Pass' and not row[a].strip() for a in ('single','selected')):
            raise ValueError('A human pass requires an existing rewrite')
        sources[row['ID']]=dict(base=r,variants={'Original':r['Original'],
            'Single':row['single'] if both else r['Original'],
            'Selected':row['selected'] if both else r['Original']},fallback=not both)
    shingles={i:{k:get_shingles(text) for k,text in r['variants'].items()} for i,r in sources.items()}
    for fold in prepared['folds']:
        if any(jaccard(a,shingles[j]['Original'])>=NEAR_DUP_THRESHOLD
               for i in fold['fit'] for a in shingles[i].values() for j in fold['assess']):
            raise ValueError(f'Cross-author near-duplicate in fold {fold["author"]}')
    return prepared,sources,expected


def view(ids,conditions,prepared,sources):
    return [dict(ID=i,source_id=i,author=sources[i]['base']['author'],variant=condition,
                 label=prepared['labels'][i]+'-wing',text=sources[i]['variants'][condition],split='train')
            for i in ids for condition in conditions]


def cluster_intervals(predictions, authors, seeds, draws=10000):
    """Resample entire authors while keeping every arm and seed paired."""
    import numpy as np

    author_index={author:i for i,author in enumerate(authors)}
    seed_index={seed:i for i,seed in enumerate(seeds)}
    arm_index={arm:i for i,arm in enumerate(ARMS)}
    labels={'Left-wing':0,'Right-wing':1}
    counts=np.zeros((len(authors),len(seeds),len(ARMS),2,3),dtype=np.int32)
    for row in predictions:
        counts[author_index[row['author']],seed_index[row['seed']],arm_index[row['arm']],
               labels[row['actual']],labels.get(row['predicted'],2)]+=1
    weights=np.random.default_rng(20261129).multinomial(
        len(authors),np.full(len(authors),1/len(authors)),size=draws)
    pooled=np.einsum('da,asmij->dsmij',weights,counts)
    actual=pooled.sum(axis=-1)
    predicted=pooled.sum(axis=-2)[...,:2]
    tp=np.diagonal(pooled[...,:2],axis1=-2,axis2=-1)
    denom=actual+predicted
    f1=np.divide(2*tp,denom,out=np.zeros_like(denom,dtype=float),where=denom>0).mean(axis=(1,3))
    return {f'{first}_minus_{second}':np.quantile(
        f1[:,arm_index[first]]-f1[:,arm_index[second]],[.025,.975]).tolist()
        for first,second in CONTRASTS}


def execute(args):
    prepared,sources,bindings=assemble(args.merge_run,args.selection,args.rewrites,args.freeze)
    if args.check_only:
        print(f'Input gates passed: {len(sources)} sources, {len(prepared["folds"])} Train-only folds.')
        return
    args.output.mkdir(parents=True,exist_ok=False)
    backend,encoder=load_backend()
    identity=encoder_identity(encoder)
    lookup,audit=encode_texts(backend,encoder,[t for r in sources.values() for t in r['variants'].values()])
    if any(row['truncated'] for row in audit):
        raise ValueError('Resolve truncation under the frozen budget before running')
    predictions=[]
    for fold in prepared['folds']:
        assess=view(fold['assess'],('Original',),prepared,sources)
        for seed in prepared['seeds']:
            init=None
            for arm,conditions in ARMS.items():
                out=args.output/f'{fold["author"]}_{seed}_{arm}'
                out.mkdir()
                training=view(fold['fit'],conditions,prepared,sources)
                runtime_head,trace,_=train_head(backend,training,lookup,seed,fold['updates'],out,
                                                'train200_loao',identity)
                init=init or trace['initial_head_sha256']
                if init!=trace['initial_head_sha256']:
                    raise ValueError('Head initialization changed between paired arms')
                scores=backend.probs(runtime_head,backend.np.array([lookup[r['text']] for r in assess]))
                predictions.extend(dict(source_id=r['ID'],author=r['author'],actual=r['label'],
                    arm=arm,seed=seed,predicted=LABELS[int(p.argmax())],probabilities=p.tolist())
                    for r,p in zip(assess,scores))
    from sklearn.metrics import f1_score
    metrics={}
    for arm in ARMS:
        metrics[arm]=[]
        for seed in prepared['seeds']:
            matched=[r for r in predictions if r['arm']==arm and r['seed']==seed]
            if len(matched)!=len(sources) or len({r['source_id'] for r in matched})!=len(sources):
                raise ValueError('Held-author predictions are not source-aligned')
            metrics[arm].append(dict(seed=seed,macro_f1=f1_score(
                [r['actual'] for r in matched],[r['predicted'] for r in matched],
                labels=['Left-wing','Right-wing'],average='macro',zero_division=0),
                inactive=sum(r['predicted'] not in ('Left-wing','Right-wing') for r in matched)))
    (args.output/'results.json').write_text(json.dumps(dict(input_sha256=bindings,
        fallback=sum(r['fallback'] for r in sources.values()),predictions=predictions,metrics=metrics,
        author_cluster_intervals=cluster_intervals(
            predictions,[fold['author'] for fold in prepared['folds']],prepared['seeds']),
        token_audit=audit),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('merge-run','selection','rewrites','freeze','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--check-only',action='store_true')
    execute(parser.parse_args())
