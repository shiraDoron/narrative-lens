"""Replay saved models on Development and measure whether minimal-pair edits change TF-IDF features.

Reads local (gitignored) prediction and model files; never reads Test rows.
"""
import json
import re
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import f1_score

EXP = Path(__file__).resolve().parents[2]
NN = EXP / 'narrative_aware_noise'
LOCAL = NN / 'local'
sys.path.insert(0, str(NN))
from contractions import expand, valid  # noqa: E402

OUT = Path(__file__).resolve().parent
LABELS = ['Left-wing', 'Right-wing']

DATELINE = re.compile(r"^(?:WASHINGTON|SAN DIEGO|PITTSBURGH)\s+[—–]\s+")
TYPO = str.maketrans({'“': '"', '”': '"', '’': "'", '‘': "'"})
TOKENS = re.compile(r"\w+|[^\w\s]")
RULES = {
    'negation_contractions': expand,
    'whitespace': lambda t: ' '.join(t.split()),
    'quote_typography': lambda t: t.translate(TYPO),
    'dateline': lambda t: DATELINE.sub('', t, count=1),
}


def guard(original, candidate, rule):
    # Copied from noise.py (which cannot be imported: it requires a missing run.py).
    if not candidate.strip() or original == candidate:
        return False
    if rule == 'negation_contractions':
        return valid(original, candidate)
    if rule == 'dateline':
        prefix = DATELINE.match(original)
        return bool(prefix and candidate == original[prefix.end():])
    if rule == 'quote_typography':
        return (original.translate(TYPO) == candidate.translate(TYPO)
                and TOKENS.findall(original.translate(TYPO)) == TOKENS.findall(candidate))
    if rule == 'whitespace':
        return '\n' not in original and '\r' not in original and TOKENS.findall(original) == TOKENS.findall(candidate)
    raise ValueError(rule)


def edit(text, rule):
    cand = RULES[rule](text)
    return cand if guard(text, cand, rule) else text


corpus = {}
for line in (EXP / 'fixed_template_repair_20261130' / 'fs209_results' / 'corpus.jsonl').read_text(encoding='utf-8').splitlines():
    r = json.loads(line)
    if r['split'] in ('train', 'val'):
        corpus[r['source_id']] = r

dev_rows = json.loads((LOCAL / 'noise' / 'development_predictions.json').read_text(encoding='utf-8'))['Original']
loao_rows = json.loads((LOCAL / 'noise' / 'train_loao_predictions.json').read_text(encoding='utf-8'))['Original']
truth = {r['id']: r['truth'] for r in dev_rows + loao_rows}
author = {r['id']: r['author'] for r in dev_rows + loao_rows}
train_ids = [r['id'] for r in loao_rows]
dev_ids = [r['id'] for r in dev_rows]
assert len(train_ids) == 96 and len(dev_ids) == 43, (len(train_ids), len(dev_ids))

res = json.loads((LOCAL / 'noise' / 'results.json').read_text(encoding='utf-8'))
seeds = res['seeds']
agg = json.loads((NN / 'deep_aggregate.json').read_text(encoding='utf-8'))

# 1) Replay frozen Original and FewShot models on Development, per seed.
replay = {}
for seed in seeds:
    orig_m = joblib.load(LOCAL / 'models' / f'Original-{seed}.joblib')
    few_m = joblib.load(LOCAL / 'models' / f'FewShot-{seed}.joblib')
    oi = list(orig_m.classes_).index('Right-wing')
    fi = list(few_m.classes_).index('Right-wing')
    orig_txt = [corpus[i]['source'] for i in dev_ids]
    few_txt = [corpus[i]['rewrite'] for i in dev_ids]
    p_oo = orig_m.predict_proba(orig_txt)[:, oi]
    p_fo = few_m.predict_proba(orig_txt)[:, fi]
    p_of = orig_m.predict_proba(few_txt)[:, oi]
    y = [truth[i] for i in dev_ids]
    def pred(p):
        return [LABELS[int(x >= .5)] for x in p]
    replay[seed] = dict(
        Original=f1_score(y, pred(p_oo), average='macro', labels=LABELS),
        FewShot_model_on_original=f1_score(y, pred(p_fo), average='macro', labels=LABELS),
        Original_model_on_fewshot=f1_score(y, pred(p_of), average='macro', labels=LABELS),
        p_oo=p_oo.tolist(), p_fo=p_fo.tolist())
reported = {seed: {k: v for k, v in agg['seed_scores'][str(seed)].items()} if str(seed) in agg['seed_scores'] else None
            for seed in seeds}

# 2) Which Development texts flip under the FewShot-trained model (seed 42 / first seed).
s0 = seeds[0]
flips = []
for k, i in enumerate(dev_ids):
    base_ok = pred([replay[s0]['p_oo'][k]])[0] == truth[i]
    alt_ok = pred([replay[s0]['p_fo'][k]])[0] == truth[i]
    if base_ok != alt_ok:
        flips.append(dict(id=i, author=author[i], truth=truth[i], original_p=round(replay[s0]['p_oo'][k], 3),
                          fewshot_model_p=round(replay[s0]['p_fo'][k], 3), original_correct=base_ok, fewshot_model_correct=alt_ok))

# 3) Minimal-pair feature check with the frozen Original vectorizer.
orig0 = joblib.load(LOCAL / 'models' / f'Original-{s0}.joblib')
tf = orig0.steps[0][1]
pairs = {}
for rule in RULES:
    pairs[rule] = []
    for i in train_ids:
        src = corpus[i]['source']
        cand = edit(src, rule)
        if cand != src:
            a = tf.transform([src])
            b = tf.transform([cand])
            diff = float(abs(a - b).sum())
            pairs[rule].append(dict(id=i, l1_tfidf_change=round(diff, 6)))
summary = {rule: dict(edited_train_sources=len(v), zero_feature_change=sum(x['l1_tfidf_change'] == 0 for x in v),
                      nonzero=sum(x['l1_tfidf_change'] > 0 for x in v)) for rule, v in pairs.items()}
# Token-level check: which non-word characters survive the TF-IDF token pattern?
sample = corpus[train_ids[0]]['source']
token_pattern_tokens = re.findall(tf.token_pattern, sample.lower())

out = dict(seeds=seeds,
           replay_dev_macro_f1={str(k): {kk: vv for kk, vv in v.items() if not kk.startswith('p_')} for k, v in replay.items()},
           reported_seed_scores=reported,
           first_seed_flips=flips,
           minimal_pair_feature_change=summary,
           tfidf_token_pattern=tf.token_pattern,
           vectorizer_params={k: v for k, v in tf.get_params().items() if k in ('ngram_range', 'sublinear_tf', 'min_df', 'stop_words', 'lowercase', 'token_pattern')})
(OUT / 'replay_models.json').write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding='utf-8')
print(json.dumps(out['replay_dev_macro_f1'], indent=1))
print('reported seed scores (first seed keys):', {k: reported[k] for k in list(reported)[:1]})
print('flips (first seed):', flips)
print('minimal pair:', summary)
print('vectorizer:', out['vectorizer_params'], 'token pattern:', tf.token_pattern)
