"""Prepare a deterministic author-disjoint Train-only experiment plan after human review."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from math import ceil
from pathlib import Path

HERE=Path(__file__).resolve().parent
HUMAN=HERE.parent/'human_validation_final_20261117'
BANK=HERE.parent/'train_collection_v2_20261117/CANDIDATES.csv'
KEY=HUMAN/'COORDINATOR_PRIVATE_KEY.csv'
SEEDS=(7,42,123,2026,31415)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def index(records,key):
    result={r[key]:r for r in records}
    if len(result)!=len(records):
        raise ValueError(f'Duplicate {key}')
    return result


def plan(run,selection=None):
    manifest=json.loads((run/'RUN_MANIFEST.json').read_text(encoding='utf-8'))
    statuses=run/'MERGED_REVIEW_STATUS.csv'
    if (manifest['handoff_manifest_sha256']!=digest(HUMAN/'HANDOFF_MANIFEST.json')
            or manifest['engine_sha256']!=digest(HUMAN/'merge_reviews.py')
            or manifest['output_sha256']['MERGED_REVIEW_STATUS.csv']!=digest(statuses)):
        raise ValueError('Human merge manifest does not bind the current schema and status file')
    bank=index(rows(BANK),'ID')
    key=index(rows(KEY),'review_id')
    merged=index(rows(statuses),'review_id')
    if key.keys()!=merged.keys() or set(bank)!={r['ID'] for r in key.values()}:
        raise ValueError('Review, coordinator and candidate inventory differ')
    if {r['split'] for r in bank.values()}!={'train'}:
        raise ValueError('Only Train sources are permitted')
    accepted={}
    for rid,r in merged.items():
        item=key[rid]
        source=bank[item['ID']]
        if source['source_sha256']!=r['source_sha256'] or source['source_sha256']!=item['source_sha256']:
            raise ValueError('Text identity does not match the human decision')
        if r['progress_status']=='verified_binary_label':
            if r['final_label'] not in ('Left','Right') or r['final_basis'] not in (
                    'two independent human agreements','independent human adjudication'):
                raise ValueError('Verified decision lacks an accepted human basis')
            accepted[item['ID']]={**source,'label':r['final_label']}

    status=dict(target=200,verified=len(accepted),available_by_label=dict(Counter(
        r['label'] for r in accepted.values())),ready_for_train_plan=False,
        bindings={p.name:digest(p) for p in (BANK,KEY,statuses,run/'RUN_MANIFEST.json')})
    if selection is None:
        return dict(status,blocker='Await an explicit frozen list of 200 verified Train sources.')
    ids=json.loads(selection.read_text(encoding='utf-8'))['source_ids']
    if len(ids)!=200 or len(set(ids))!=200 or not set(ids)<=accepted.keys():
        raise ValueError('Expected 200 unique human-verified IDs')
    selected=[accepted[i] for i in sorted(ids)]
    if len({r['article_group'] for r in selected})!=200 or len({r['source_url'] for r in selected})!=200 or len({r['source_sha256'] for r in selected})!=200:
        raise ValueError('Selected source groups, URLs and texts must be disjoint')
    authors=sorted({r['author'] for r in selected})
    if len(authors)!=9:
        raise ValueError('This plan expects the nine frozen Train authors')
    folds=[]
    for author in authors:
        fit=[r for r in selected if r['author']!=author]
        assess=[r for r in selected if r['author']==author]
        if {r['label'] for r in fit}!={'Left','Right'}:
            raise ValueError(f'Fold lacks a fitting class: {author}')
        folds.append(dict(author=author,fit=[r['ID'] for r in fit],assess=[r['ID'] for r in assess],
                          fit_counts=dict(Counter(r['label'] for r in fit)),
                          assess_counts=dict(Counter(r['label'] for r in assess)),
                          batch=16,updates=20*ceil(len(fit)/16)))
    status['bindings'][selection.name]=digest(selection)
    return dict(status,ready_for_train_plan=True,seeds=SEEDS,folds=folds,
                labels={r['ID']:r['label'] for r in selected},
                caveat='Planning output only; execution also requires human rewrite QC and signed freeze.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--merge-run',type=Path,required=True)
    parser.add_argument('--selection',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=plan(args.merge_run,args.selection)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(f'{result["verified"]}/200 verified; plan ready: {result["ready_for_train_plan"]}')
