"""Recompute paired sensitivity on the saved nine-source Train pilot."""
import csv
import hashlib
import itertools
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
MINIMAL = HERE.parent / 'minimal_followup_20261117'
PILOT = HERE.parent / 'styleremix_20261122'
METHODS = ('Original', 'Style', 'Minimal_v3')
NARRATIVE_GUARDS = ('guard_attribution', 'guard_framing_anchors', 'guard_negation',
                    'guard_certainty', 'guard_future_tense', 'guard_quotations')


def read(name, id_column, method_column):
    with name.open(encoding='utf-8-sig', newline='') as stream:
        rows = [r for r in csv.DictReader(stream) if r[method_column] in METHODS]
    keyed = {(r[id_column], r[method_column]): r for r in rows}
    if len(rows) != len(keyed):
        raise ValueError(f'Duplicate matched rows in {name.name}')
    return keyed


def flag(value):
    if value not in {'True', 'False'}:
        raise ValueError(f'Unexpected boolean: {value}')
    return value == 'True'


def paired(left, right):
    diffs = [a-b for a, b in zip(left, right)]
    observed = sum(diffs)
    magnitudes = [abs(d) for d in diffs if d]
    signs = [sum(s*d for s, d in zip(pattern, magnitudes))
             for pattern in itertools.product((-1, 1), repeat=len(magnitudes))]
    return dict(first_higher=sum(d > 0 for d in diffs), equal=diffs.count(0),
                second_higher=sum(d < 0 for d in diffs), mean_delta=mean(diffs),
                exact_p=sum(abs(s) >= abs(observed)-1e-12 for s in signs)/len(signs),
                leave_one_out_mean_delta_range=[
                    min(mean(diffs[:i]+diffs[i+1:]) for i in range(len(diffs))),
                    max(mean(diffs[:i]+diffs[i+1:]) for i in range(len(diffs)))])


def run():
    cohort = MINIMAL / 'analysis_cohort.csv'
    with cohort.open(encoding='utf-8-sig', newline='') as stream:
        source_rows = list(csv.DictReader(stream))
    ids = [row['row_id'] for row in source_rows]
    if len(ids) != 9 or len(set(ids)) != 9 or {r['split'] for r in source_rows} != {'train'}:
        raise ValueError('Expected the frozen Train pilot')
    guards_path = MINIMAL / 'rewrite_validation.csv'
    metrics_path = MINIMAL / 'PILOT_METRICS.csv'
    predictions_path = PILOT / 'author_predictions.csv'
    summary_path = PILOT / 'summary.json'
    guards = read(guards_path, 'row_id', 'condition')
    style = read(metrics_path, 'ID', 'method')
    authors = read(predictions_path, 'id', 'method')
    excluded = set(json.loads(summary_path.read_text())['quarantined_query_ids'])
    results = {}
    for group, selection in [('historical_9', ids), ('without_quarantined', [i for i in ids if i not in excluded])]:
        values = {m: {k: [] for k in ('preservation', 'style', 'joint', 'narrative_guard_bundle',
                                     'author_correct', 'author_prediction_changed', 'word_edit_fraction')}
                  for m in METHODS}
        for row_id, method in itertools.product(selection, METHODS):
            key = row_id, method
            g, s, a = guards[key], style[key], authors[key]
            preservation, change = flag(g['passed']), flag(s['substantial_style_change'])
            row_values = (preservation, change, preservation and change,
                          all(flag(g[k]) for k in NARRATIVE_GUARDS), flag(a['correct']),
                          a['predicted_author'] != authors[row_id, 'Original']['predicted_author'],
                          float(s['word_edit_fraction']))
            for metric, value in zip(values[method], row_values):
                values[method][metric].append(value)
        results[group] = dict(n=len(selection),
                              methods={m: {k: mean(xs) if k == 'word_edit_fraction' else sum(xs)
                                           for k, xs in metrics.items()} for m, metrics in values.items()},
                              style_minus_minimal={k: paired(values['Style'][k], values['Minimal_v3'][k])
                                                   for k in values['Style']},
                              authorship_transitions_from_original={
                                  m: paired(values[m]['author_correct'], values['Original']['author_correct'])
                                  for m in METHODS[1:]})
    inputs = [cohort, guards_path, metrics_path, predictions_path, summary_path]
    payload = dict(narrative_guard_bundle=NARRATIVE_GUARDS, excluded=sorted(excluded),
                   input_sha256={str(p.relative_to(HERE.parent).as_posix()):
                                 hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                   results=results)
    (HERE / 'results.json').write_text(json.dumps(payload, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    run()
