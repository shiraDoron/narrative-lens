"""Produce a coordinator-only, author-interleaved review order and label coverage audit."""
from collections import Counter, defaultdict, deque
import json

from prepare_main import BANK, HERE, KEY, digest, rows

POOL=HERE.parent/'minimal_meaning_v1_20261117/TRAIN_POOL_202.csv'


def run():
    candidates=rows(BANK)
    pool=rows(POOL)
    if {r['split'] for r in candidates}!={'train'} or {r['split'] for r in pool}!={'train'}:
        raise ValueError('Expected Train-only inventories')
    proposals={(r['ID'],r['source_sha256']):r['proposed_binary_label'].strip() for r in pool}
    review_ids={r['ID']:r['review_id'] for r in rows(KEY)}
    if set(review_ids)!={r['ID'] for r in candidates}:
        raise ValueError('Coordinator IDs and candidate IDs differ')
    counts=defaultdict(Counter)
    for r in candidates:
        prior=proposals.get((r['ID'],r['source_sha256']))
        counts[r['author']][prior or 'no_matched_proposal']+=1
    authors=sorted(counts)
    queue=[]
    for priority in ('True','False'):
        groups={a:deque(sorted([
            r for r in candidates if r['author']==a and r['priority_political_review']==priority
        ],key=lambda r:(-float(r['triage_score']),r['ID']))) for a in authors}
        while any(groups.values()):
            for author, group in groups.items():
                if group:
                    r=group.popleft()
                    queue.append(dict(review_id=review_ids[r['ID']],author=author,
                                      priority_cue=priority=='True'))
    assert len(queue)==len(candidates)==348
    (HERE/'train200_priority.json').write_text(json.dumps(dict(
        proposals_by_author={a:dict(c) for a,c in counts.items()},
        human_label_counts={},priority_order_coordinator_only=queue,
        rule='Priority cues first, interleave authors; proposed labels are audit-only.',
        input_sha256={p.name:digest(p) for p in (BANK,KEY,POOL)}),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
