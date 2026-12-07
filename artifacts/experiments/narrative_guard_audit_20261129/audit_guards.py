"""Score construction-defined controls using the unchanged frozen validation engine."""
import csv
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / 'style_intervention_v2_20261026/study.py'
NARRATIVE = ('negation', 'future_tense', 'certainty', 'attribution', 'framing_anchors', 'quotations')


def score(rows):
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      TOKENIZERS_PARALLELISM='false')
    import torch
    torch.set_num_threads(min(4, torch.get_num_threads()))
    spec = importlib.util.spec_from_file_location('frozen_style_study', STUDY)
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    with tempfile.TemporaryDirectory(prefix='frozen-narrative-') as directory:
        study.OUT = Path(directory)
        (study.OUT/'generated_rewrites.jsonl').write_text(
            ''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
        with (study.OUT/'analysis_cohort.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(('row_id', 'author', 'narrative_name', 'split'))
            writer.writerows((r['row_id'], 'synthetic', 'synthetic', 'train') for r in rows)
        study.load_engine().validate()
        with (study.OUT/'rewrite_validation.csv').open(encoding='utf-8-sig', newline='') as stream:
            scores = list(csv.DictReader(stream))
    if [r['row_id'] for r in scores] != [r['row_id'] for r in rows]:
        raise ValueError('Frozen scoring changed row order')
    return scores


def run():
    controls = HERE/'controls.json'
    designs = json.loads(controls.read_text(encoding='utf-8-sig'))
    rows = []
    for split, cases in designs.items():
        for axis, source, unchanged, changed in cases:
            for target, text in [('preserved', unchanged), ('changed', changed)]:
                rows.append(dict(row_id=f'{split}-{axis}-{target}', condition='synthetic_control',
                                 original=source, rewrite=text, truncated=False, partition=split,
                                 axis=axis, expected=target))
    results = []
    for row, scores in zip(rows, score(rows)):
        flags = [k for k in NARRATIVE if scores[f'guard_{k}']=='False']
        results.append({**row, 'narrative_flags': flags,
                        'nli_pass': scores['guard_bidirectional_nli']=='True',
                        'forward': float(scores['entailment_forward']),
                        'reverse': float(scores['entailment_reverse']),
                        'full_pass': scores['passed']=='True', 'failure_reasons': scores['rejection_reasons']})
    output = dict(controls_sha256=sha256(controls.read_bytes()).hexdigest(),
                  frozen_study_sha256=sha256(STUDY.read_bytes()).hexdigest(),
                  engine_sha256=sha256((HERE.parent/'verified_human_style_followup_20261026/experiment.py').read_bytes()).hexdigest(),
                  labels='Defined by construction; no human approval', results=results)
    (HERE/'guard_results.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
