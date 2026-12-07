"""Build a 45-source calibration subset from the immutable Train200 handoff."""
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
HANDOFF = HERE.parent / 'human_validation_final_20261117'
COLLECTION = HERE.parent / 'train_collection_v2_20261117'
SEED = '20261129-train200-calibration'
QUOTAS = {'True': 3, 'False': 2}
FIELDS = ['review_id', 'Original', 'label', 'evidence_span', 'reason', 'confidence',
          'reviewer_type', 'reviewer_id', 'review_date', 'assistance_used']
START = """# סבב כיול של 45 קטעים

סקרו כל קטע באופן עצמאי מתוך הטקסט בלבד. עבדו על עותק של REVIEW.csv.
השאירו מזהים וטקסטים ללא שינוי. בחרו Left, Right או Unclear ונמקו.
לתווית בינארית הוסיפו ציטוט מדויק. הוסיפו ביטחון 1–3, reviewer_type=human,
מזהה סוקר קבוע ותאריך YYYY-MM-DD. ציינו assistance_used=none אם לא נעשה שימוש בסיוע.
אפשר להחזיר טופס חלקי. סיבת Unclear מתועדת בשדה reason.
אל תשתפו תשובות עם הסוקר האחר ואל תיעזרו ב־AI לקביעת תווית.
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def indexed(rows, field):
    index = {row[field]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f'Duplicate {field}')
    return index


def pick(key, authors):
    selection = set()
    for author in authors:
        for priority, quota in QUOTAS.items():
            eligible = [row['review_id'] for row in key.values()
                        if row['author'] == author and row['priority_block'] == priority]
            if len(eligible) < quota:
                raise ValueError(f'Insufficient candidates for {author}/{priority}')
            eligible.sort(key=lambda rid: sha(f'{SEED}:{rid}'.encode()))
            selection.update(eligible[:quota])
    return selection


def packet(path, forms):
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=FIELDS, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(forms)
    files = {'REVIEW.csv': buffer.getvalue().encode('utf-8-sig'),
             'START_HE.md': START.encode('utf-8')}
    with ZipFile(path, 'w') as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, date_time=(2026, 11, 29, 12, 0, 0))
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)


def run():
    manifest_path = HANDOFF / 'HANDOFF_MANIFEST.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    key_path = HANDOFF / 'COORDINATOR_PRIVATE_KEY.csv'
    forms_paths = {role: HANDOFF / f'reviewer_{role}/REVIEW.csv' for role in 'AB'}
    candidates_path = COLLECTION / 'CANDIDATES.csv'
    quarantine_path = COLLECTION / 'QUARANTINED_SOURCES.csv'
    for path in (key_path, *forms_paths.values()):
        relative = path.relative_to(HANDOFF).as_posix().replace('/', '\\')
        if sha(path.read_bytes()) != manifest['output_sha256'][relative]:
            raise ValueError(f'Handoff source has changed: {relative}')
    if sha(candidates_path.read_bytes()) != manifest['source_csv_sha256']:
        raise ValueError('Candidate bank has changed')
    key = indexed(load(key_path), 'review_id')
    candidates = indexed(load(candidates_path), 'ID')
    blocked = {row['source_url'] for row in load(quarantine_path)}
    if (len(key) != len(candidates) or len(candidates) != 348
            or {row['ID'] for row in key.values()} != candidates.keys()
            or len({row['article_group'] for row in key.values()}) != 348
            or {row['split'] for row in candidates.values()} != {'train'}
            or {row['source_url'] for row in candidates.values()} & blocked):
        raise ValueError('Expected 348 unique eligible Train articles')
    for row in key.values():
        candidate = candidates[row['ID']]
        if (candidate['author'] != row['author'] or candidate['source_url'] != row['source_url']
                or candidate['article_group'] != row['article_group']
                or candidate['priority_political_review'] != row['priority_block']):
            raise ValueError('Candidate and coordinator metadata disagree')
    authors = sorted({row['author'] for row in key.values()})
    if len(authors) != 9:
        raise ValueError('Expected nine Train authors')
    selected = pick(key, authors)
    orders = {}
    outputs = {}
    for role, path in forms_paths.items():
        forms = load(path)
        if indexed(forms, 'review_id').keys() != key.keys():
            raise ValueError('Canonical reviewer forms disagree')
        for row in forms:
            meta = key[row['review_id']]
            if (list(row) != FIELDS or any(row[field] for field in FIELDS[2:])
                    or row['Original'] != candidates[meta['ID']]['Original']
                    or sha(row['Original'].encode()) != meta['source_sha256']):
                raise ValueError('Canonical reviewer source or blank answers differ')
        subset = [row for row in forms if row['review_id'] in selected]
        orders[role] = [row['review_id'] for row in subset]
        output = HERE / f'REVIEWER_{role}_CALIBRATION_ONLY.zip'
        packet(output, subset)
        outputs[output.name] = sha(output.read_bytes())
    if orders['A'] == orders['B']:
        raise ValueError('Reviewer orders should differ')
    payload = {
        'selection_seed': SEED,
        'candidate_sources': len(candidates),
        'calibration_sources': len(selected),
        'remaining_outside_calibration': len(candidates)-len(selected),
        'priority_counts': dict(Counter(key[rid]['priority_block'] for rid in selected)),
        'reviewed_by_humans_in_this_artifact': 0,
        'verified_target': 200,
        'coordinator_only_reviewer_orders': orders,
        'calibration_sources_per_author': dict(sorted(Counter(key[rid]['author'] for rid in selected).items())),
        'inputs_sha256': {path.relative_to(HERE.parent).as_posix(): sha(path.read_bytes())
                          for path in (manifest_path, key_path, candidates_path, quarantine_path, *forms_paths.values())},
        'outputs_sha256': outputs,
    }
    (HERE / 'CALIBRATION_MANIFEST.json').write_text(
        json.dumps(payload, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    print(f'Prepared two compatible blank packets for {len(selected)} Train sources.')


if __name__ == '__main__':
    run()
