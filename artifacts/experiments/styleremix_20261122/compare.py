"""Compare the three saved treatments on the nine historical Train sources."""

import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MINIMAL = HERE.parent / 'minimal_followup_20261117'
BANK = HERE.parent / 'train_collection_v2_20261117' / 'CANDIDATES.csv'
QUARANTINE = BANK.with_name('QUARANTINED_SOURCES.csv')
METHODS = ('Original', 'Style', 'Minimal_v3')

sys.path[:0] = [str(ROOT / 'src'), str(MINIMAL)]
from narrative_lens.data.text_dedup import NEAR_DUP_THRESHOLD, get_shingles, jaccard
from style_analysis import load_features


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main(pilot=None):
    cohort = {r['row_id']: r for r in read(MINIMAL / 'analysis_cohort.csv')}
    assert len(cohort) == 9 and {r['split'] for r in cohort.values()} == {'train'}
    texts_path = MINIMAL / 'generated_rewrites.jsonl'
    variants = [json.loads(line) for line in texts_path.read_text(encoding='utf-8').splitlines()]
    texts = {(r['row_id'], r['condition']): r['rewrite'] for r in variants}
    for row in variants:
        assert row['original'] == texts[row['row_id'], 'Original']

    pool_path = HERE.parent / 'minimal_meaning_v1_20261117' / 'TRAIN_POOL_202.csv'
    source_urls = {r['ID']: r['source_url'] for r in read(pool_path) if r['ID'] in cohort}
    assert len(set(source_urls.values())) == 9
    quarantined_urls = {r['source_url'] for r in read(QUARANTINE)}
    quarantined_queries = {i for i, url in source_urls.items() if url in quarantined_urls}
    bank = read(BANK)
    assert {r['split'] for r in bank} == {'train'}
    candidate_authors = {r['author'] for r in cohort.values()}
    query_shingles = [get_shingles(texts[i, method]) for i in cohort for method in METHODS]
    ref = []
    excluded = []
    for row in bank:
        shingles = get_shingles(row['Original'])
        if row['ID'] in cohort or row['source_url'] in source_urls.values():
            excluded.append([row['ID'], 'pilot source'])
        elif any(jaccard(shingles, q) >= NEAR_DUP_THRESHOLD for q in query_shingles):
            excluded.append([row['ID'], 'lexical overlap'])
        else:
            ref.append(row)
    assert {r['author'] for r in ref} == candidate_authors
    assert len({r['article_group'] for r in ref}) == len(ref)
    feature, feature_paths = load_features()
    probe = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=2000, random_state=42))
    probe.fit([feature(r['Original']) for r in ref], [r['author'] for r in ref])

    guards_path = MINIMAL / 'rewrite_validation.csv'
    metrics_path = MINIMAL / 'PILOT_METRICS.csv'
    surface_path = MINIMAL / 'SURFACE_STYLE_66.csv'
    guards = {(r['row_id'], r['condition']): r for r in read(guards_path)}
    metrics = {(r['ID'], r['method']): r for r in read(metrics_path)}
    surface = {(r['ID'], r['method']): r for r in read(surface_path)}
    methods = METHODS
    extra_paths = []
    if pilot is not None:
        import numpy as np
        from prepare import previous

        method = 'StyleRemix'
        methods = (*METHODS, method)
        pilot_data = pilot / 'generated_rewrites.jsonl'
        pilot_guards = pilot / 'rewrite_validation.csv'
        scale_path = ROOT / 'artifacts/experiments/style_intervention_v2_20261026/style_feature_scaling.json'
        extra_paths = [pilot_data, pilot_guards, scale_path]
        scale = np.array(json.loads(scale_path.read_text(encoding='utf-8'))['scale'])
        guards.update({(r['row_id'], r['condition']): r for r in read(pilot_guards)})
        measures = previous.frozen_style_metrics()
        for line in pilot_data.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            key = row['row_id'], method
            original, rewrite = texts[row['row_id'], 'Original'], row['rewrite']
            texts[key] = rewrite
            metrics[key] = {k: str(v) for k, v in measures(original, rewrite).items()}
            surface[key] = dict(standardized_mean_abs_change=float(
                np.mean(np.abs(np.array(feature(rewrite)) - np.array(feature(original))) / scale)
            ))
    results = {}
    predictions = []
    for method in methods:
        keys = [(i, method) for i in cohort]
        pred = probe.predict([feature(texts[key]) for key in keys])
        correct = [str(p) == cohort[i]['author'] for (i, _), p in zip(keys, pred)]
        for (i, _), p, ok in zip(keys, pred, correct):
            predictions.append(dict(id=i, method=method, author=cohort[i]['author'],
                                    predicted_author=str(p), correct=ok))
        passed = [guards[key]['passed'] == 'True' for key in keys]
        style = [metrics[key]['substantial_style_change'] == 'True' for key in keys]
        results[method] = dict(
            n=len(keys), automatic_preservation_pass=sum(passed),
            substantial_style_change=sum(style),
            both=sum(p and s for p, s in zip(passed, style)),
            standardized_surface_change=mean(float(surface[k]['standardized_mean_abs_change']) for k in keys),
            sentence_length_relative_change=mean(float(metrics[k]['sentence_mean_relative_change']) for k in keys),
            punctuation_l1_per100=mean(float(metrics[k]['punctuation_l1_per100']) for k in keys),
            word_edit_fraction=mean(float(metrics[k]['word_edit_fraction']) for k in keys),
            author_top1_correct=sum(correct),
            author_top1_correct_without_quarantined=sum(
                ok for (i, _), ok in zip(keys, correct) if i not in quarantined_queries
            ),
        )
    if pilot is None:
        results['StyleRemix'] = dict(n=0, **{k: None for k in results['Original'] if k != 'n'})
    paths = [MINIMAL / 'analysis_cohort.csv', texts_path, pool_path, BANK, QUARANTINE, guards_path,
             metrics_path, surface_path, *feature_paths, *extra_paths]
    if pilot is not None:
        remix_shingles = [get_shingles(texts[i, 'StyleRemix']) for i in cohort]
        overlap = [r['ID'] for r in ref if any(
            jaccard(get_shingles(r['Original']), x) >= NEAR_DUP_THRESHOLD for x in remix_shingles
        )]
    summary = dict(methods=results, reference_count=len(ref), reference_exclusions=excluded,
                   quarantined_query_ids=sorted(quarantined_queries),
                   reference_count_by_author={a: sum(r['author'] == a for r in ref)
                                              for a in sorted(candidate_authors)},
                   input_sha256={(p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.name):
                                 hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in paths})
    if pilot is not None:
        summary['remix_probe_reference_lexical_overlap'] = overlap
        manifest_path = pilot / 'run_manifest.json'
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            if 'variant' in manifest:
                summary['styleremix_variant'] = manifest['variant']
    destination = pilot or HERE
    (destination / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    with (destination / 'author_predictions.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(predictions[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(predictions)


if __name__ == '__main__':
    main()
