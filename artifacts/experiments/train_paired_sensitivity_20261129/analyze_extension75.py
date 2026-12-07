"""Matched 75-source Train analysis by method and by author."""
import csv
from collections import Counter
import hashlib
from itertools import product
import json
from math import comb
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / 'data_completion_20261109'
KEY = STUDY / 'PRIVATE_SPLIT_AND_LABEL_KEY_75.csv'
QC = STUDY / 'runs/extension_v1_run01/QC_COMPARISON_BY_ID_75.csv'
TRAIN_POOL = HERE.parent / 'minimal_meaning_v1_20261117/TRAIN_POOL_202.csv'
QUARANTINE = HERE.parent / 'train_collection_v2_20261117/QUARANTINED_SOURCES.csv'
METHODS = ('Style', 'Paraphrase')
GUARDS = ('attribution', 'framing_anchors', 'negation', 'certainty', 'future_tense', 'quotations')
METRICS = ('preservation', 'substantial_style', 'joint', 'narrative_guard_bundle')


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def truth(value):
    if value not in {'True', 'False'}:
        raise ValueError('Expected a saved boolean')
    return value == 'True'


def matched(values):
    only_style = sum(a and not b for _, a, b in values)
    only_paraphrase = sum(b and not a for _, a, b in values)
    discordant = only_style + only_paraphrase
    exact_p = min(1, 2 * sum(comb(discordant, k) for k in range(min(only_style, only_paraphrase)+1))
                  / 2**discordant)
    authors = sorted({a for a, _, _ in values})
    author_deltas = {
        author: mean(int(a)-int(b) for label, a, b in values if label == author)
        for author in authors
    }
    omitted = [mean(int(a)-int(b) for label, a, b in values if label != author)
               for author in authors]
    observed = abs(sum(author_deltas.values()))
    permutations = [
        abs(sum(sign*delta for sign, delta in zip(signs, author_deltas.values())))
        for signs in product((-1, 1), repeat=len(authors))
    ]
    return dict(style_pass=sum(a for _, a, _ in values),
                paraphrase_pass=sum(b for _, _, b in values),
                style_only=only_style, paraphrase_only=only_paraphrase,
                both_pass=sum(a and b for _, a, b in values),
                neither_pass=sum(not a and not b for _, a, b in values),
                exact_mcnemar_p=exact_p,
                exact_author_signflip_p=sum(p >= observed-1e-12 for p in permutations)/len(permutations),
                macro_author_delta=mean(author_deltas.values()),
                leave_one_author_out_delta_range=[min(omitted), max(omitted)],
                author_delta=author_deltas)


def inspect_pair(row, method):
    prefix = method + '_'
    flags = {key.removeprefix(prefix + 'guard_'): truth(value)
             for key, value in row.items() if key.startswith(prefix + 'guard_')}
    preservation = truth(row[prefix + 'passed'])
    style = truth(row[prefix + 'substantial_style_change'])
    return dict(preservation=preservation, substantial_style=style, joint=preservation and style,
                narrative_guard_bundle=all(flags[guard] for guard in GUARDS),
                exact_copy=truth(row[prefix + 'exact_copy']),
                style_change_group=row[prefix + 'style_change_group'],
                word_edit_fraction=float(row[prefix + 'word_edit_fraction']),
                failed_guards=sorted(guard for guard, passed in flags.items() if not passed))


def error_patterns(pairs):
    report = {}
    for method in METHODS:
        results = [p[method] for p in pairs]
        body_failures = [r for r in results if not r['narrative_guard_bundle']]
        result = dict(
            guard_failure_counts=dict(sorted(Counter(g for r in results for g in r['failed_guards']).items())),
            narrative_failure_signatures=dict(sorted(Counter(
                '+'.join(g for g in GUARDS if g in r['failed_guards']) for r in body_failures).items())),
            joint_failure_reasons=dict(sorted(Counter(
                '+'.join(k for k in ('preservation', 'substantial_style') if not r[k])
                for r in results if not r['joint']).items())),
            narrative_pass_among_exact_copies=sum(r['exact_copy'] and r['narrative_guard_bundle'] for r in results),
            exact_copies=sum(r['exact_copy'] for r in results))
        noncopies = [r for r in results if not r['exact_copy']]
        result['narrative_pass_among_noncopies'] = sum(r['narrative_guard_bundle'] for r in noncopies)
        result['noncopies'] = len(noncopies)
        report[method] = result
    report['narrative_flag_contrasts'] = {
        guard: matched([(p['author'], guard not in p['Style']['failed_guards'],
                         guard not in p['Paraphrase']['failed_guards']) for p in pairs])
        for guard in GUARDS
    }
    ordered = sorted(report['narrative_flag_contrasts'].values(), key=lambda r: r['exact_mcnemar_p'])
    adjusted = 0
    for rank, result in enumerate(ordered):
        adjusted = max(adjusted, min(1, (len(ordered)-rank)*result['exact_mcnemar_p']))
        result['holm_mcnemar_p'] = adjusted
    return report


def run():
    key, comparisons = rows(KEY), rows(QC)
    authors = {r['ID']: r['author'] for r in key}
    ids = [r['ID'] for r in comparisons]
    if (len(key) != 75 or len(ids) != 75 or len(set(ids)) != 75 or set(ids) != authors.keys()
            or {r['split'] for r in key} != {'train'}):
        raise ValueError('Expected exactly the matched 75 Train sources')
    source_urls = {r['ID']: r['source_url'] for r in rows(TRAIN_POOL) if r['ID'] in authors}
    if source_urls.keys() != authors.keys():
        raise ValueError('Missing historical source URL')
    excluded_urls = {r['source_url'] for r in rows(QUARANTINE)}
    excluded_ids = {i for i, url in source_urls.items() if url in excluded_urls}
    metrics = {k: [] for k in METRICS}
    clean_metrics = {k: [] for k in metrics}
    pairs = []
    for row in comparisons:
        pair = dict(id=row['ID'], author=authors[row['ID']], quarantined=row['ID'] in excluded_ids,
                    **{method: inspect_pair(row, method) for method in METHODS})
        pairs.append(pair)
        for name in metrics:
            entry = (pair['author'], pair['Style'][name], pair['Paraphrase'][name])
            metrics[name].append(entry)
            if row['ID'] not in excluded_ids:
                clean_metrics[name].append(entry)
    payload = dict(n=len(ids), authors=len(set(authors.values())),
                   input_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in (KEY, QC, TRAIN_POOL, QUARANTINE)},
                   metrics={k: matched(v) for k, v in metrics.items()},
                   error_patterns=error_patterns(pairs),
                   quarantine_sensitivity=dict(n=len(ids)-len(excluded_ids),
                                               excluded=sorted(excluded_ids),
                                               metrics={k: matched(v) for k, v in clean_metrics.items()}))
    (HERE / 'extension75_results.json').write_text(json.dumps(payload, indent=2)+'\n', encoding='utf-8')
    (HERE / 'extension75_by_source.json').write_text(json.dumps(pairs, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    run()
