"""Test pragmatic foregrounding with controlled fact-preserving order swaps."""
import json

from hard_nli import HERE, score

PAIRS=(
    ('The tax credit helped renters. The tax credit increased administrative costs.',
     'The tax credit increased administrative costs. The tax credit helped renters.'),
    ('Although the transport reform reduced delays, fares increased.',
     'Although fares increased, the transport reform reduced delays.'),
    ('The city met the legal deadline but excluded neighborhood groups from the hearing.',
     'The city excluded neighborhood groups from the hearing but met the legal deadline.'),
    ('The contract created jobs, yet the river remained polluted.',
     'The river remained polluted, yet the contract created jobs.'),
    ('Residents gained bus service. Officials predicted higher operating costs.',
     'Officials predicted higher operating costs. Residents gained bus service.'),
    ('The court upheld the rule, but the author considered it unfair.',
     'The author considered the rule unfair, but the court upheld it.'),
)


def run():
    rows=[dict(row_id=f'foreground-{i}',condition='pragmatic_probe',original=a,
               rewrite=b,truncated=False) for i,(a,b) in enumerate(PAIRS)]
    result=[]
    for row,out in zip(rows,score(rows)):
        result.append(dict(**row,nli_pass=out['guard_bidirectional_nli']=='True',
                           min_nli=min(float(out['entailment_forward']),float(out['entailment_reverse'])),
                           full_pass=out['passed']=='True',failure_reasons=out['rejection_reasons']))
    (HERE/'foregrounding_results.json').write_text(json.dumps(dict(
        note='Both atomic propositions preserved by construction; prominence/scope is a human-rating hypothesis.',
        results=result),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
