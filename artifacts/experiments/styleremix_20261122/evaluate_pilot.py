"""Score a completed StyleRemix run with the frozen Train-only comparison."""

import argparse
import csv
import importlib.util
import json
import os
from pathlib import Path
import random
import shutil

from compare import main as compare
from run_pilot import HERE, MINIMAL, SLIDERS, UPSTREAM_COMMIT, digest, read_json, read_jsonl


def evaluate(run, output):
    manifest = read_json(run / 'run_manifest.json')
    data = run / 'generated_rewrites.jsonl'
    if (manifest['upstream_commit'] != UPSTREAM_COMMIT or manifest['smoke'] or manifest['count'] != 9
            or manifest['sliders'] != SLIDERS or manifest['outputs_sha256'] != digest(data)
            or manifest['checkpoints_sha256'] != digest(HERE / 'checkpoints.json')):
        raise ValueError('Expected an intact, complete nine-text pilot')
    saved = read_jsonl(MINIMAL / 'generated_rewrites.jsonl')
    originals = {r['row_id']: r['original'] for r in saved if r['condition'] == 'Original'}
    rows = read_jsonl(data)
    if (len(rows) != 9 or {r['row_id']: r['original'] for r in rows} != originals
            or any(r['condition'] != 'StyleRemix' for r in rows)):
        raise ValueError('Pilot outputs do not match the nine historical Originals')
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError('Use a fresh evaluation directory')
    shutil.copyfile(data, output / data.name)
    shutil.copyfile(run / 'run_manifest.json', output / 'run_manifest.json')
    shutil.copyfile(MINIMAL / 'analysis_cohort.csv', output / 'analysis_cohort.csv')

    arms = {'Style', 'Minimal_v3'}
    pairs = [r for r in saved if r['condition'] in arms] + rows
    random.Random(20261122).shuffle(pairs)
    with ((output / 'political_review_blind.csv').open('x', encoding='utf-8', newline='') as blind,
          (output / 'political_review_key.csv').open('x', encoding='utf-8', newline='') as key):
        fields = ['review_id', 'original', 'rewrite', 'claim_preserved', 'stance_preserved',
                  'framing_preserved', 'attribution_preserved', 'evidence', 'reviewer']
        packet = csv.DictWriter(blind, fieldnames=fields)
        packet.writeheader()
        lookup = csv.writer(key)
        lookup.writerow(['review_id', 'row_id', 'condition'])
        for number, pair in enumerate(pairs, 1):
            review_id = f'SR{number:03d}'
            packet.writerow(dict(review_id=review_id, original=pair['original'], rewrite=pair['rewrite']))
            lookup.writerow([review_id, pair['row_id'], pair['condition']])

    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
    from prepare import previous

    spec = importlib.util.spec_from_file_location('frozen_style_study', previous.STUDY)
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    study.OUT = output
    study.load_engine().validate()
    compare(output)
    print(json.dumps(read_json(output / 'summary.json')['methods'], indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    evaluate(args.run.resolve(), args.output.resolve())
