"""Compare generation arms with the frozen screen and exploratory candidate selection."""
import json
from pathlib import Path
from statistics import mean

from audit_guards import score

HERE=Path(__file__).resolve().parent


def run():
    pilot=json.loads((HERE/'anchor_pilot.json').read_text(encoding='utf-8'))
    rows=[]
    for c in pilot['cases']:
        for arm, options in c['beams'].items():
            for k, option in enumerate(options):
                rows.append(dict(row_id=f'{c["case"]}/{arm}/{k}', condition=arm,
                                 original=c['original'], rewrite=option['text'], truncated=False))
        rows.append(dict(row_id=f'{c["case"]}/identity/0',condition='identity',
                         original=c['original'],rewrite=c['original'],truncated=False))
    by_id={r['row_id']:r for r in score(rows)}
    selected=[]
    summary={}
    for c in pilot['cases']:
        key=c['case']
        def evaluation(arm,k):
            r=by_id[f'{key}/{arm}/{k}']
            option = c['beams'][arm][k] if arm!='identity' else dict(
                expected_anchor_retained=True,edits=0,changed_sentences=0)
            return dict(arm=arm,rank=k,anchor_exact=option['expected_anchor_retained'],
                        edits=option['edits'],changed_sentences=option['changed_sentences'],
                        frozen_pass=r['passed']=='True',
                        minimum_nli=min(float(r['entailment_forward']),float(r['entailment_reverse'])),
                        failure_reasons=r['rejection_reasons'])
        options=[evaluation('unconstrained',k) for k in range(3)]
        rerank=max(range(3),key=lambda k: (
            c['beams']['unconstrained'][k]['protected_spans_retained'],
            options[k]['minimum_nli'], -k))
        arms={a:evaluation(a,0) for a in ('identity','unconstrained','sentence_lock','span_lock')}
        arms['span_and_edit_selection']=evaluation('unconstrained',c['selected_unconstrained_index'])
        arms['span_and_nli_selection']=evaluation('unconstrained',rerank)
        selected.append(dict(case=key,arms=arms,unconstrained_candidates=options))
    for arm in selected[0]['arms']:
        records=[r['arms'][arm] for r in selected]
        summary[arm]=dict(n=len(records), exact_anchor=sum(r['anchor_exact'] for r in records),
                          frozen_pass=sum(r['frozen_pass'] for r in records),
                          mean_word_edit=mean(r['edits'] for r in records),
                          changed_sentences=sum(r['changed_sentences'] for r in records))
    (HERE/'anchor_scores.json').write_text(json.dumps(dict(summary=summary,by_case=selected,
        circularity='NLI outcomes for the NLI-selected arm are in-sample selection diagnostics.'),
        indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
