"""Train-only selection, single Development evaluation for feature-level noise neutralization.

Protocol (fixed before running):
1. Train LOAO (9 authors): each outer fold fits feature statistics on the other 8 authors only.
   Hyperparameters are chosen by pooled Train LOAO macro-F1 at threshold 0.5.
2. Development (historical, 4 authors) is scored once, with the Train-chosen configuration, after
   fitting on all Train rows. It is never used for choosing anything.
3. Test is never loaded.
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, matthews_corrcoef, roc_auc_score, accuracy_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
NOISE = HERE.parents[1] / 'narrative_aware_noise'
sys.path.insert(0, str(NOISE))

import noise  # noqa: E402  (reuses the frozen loader and corpus wiring)
import feature_noise_neutralization as fnn  # noqa: E402

CORPUS = noise.OLD / 'fs209_results' / 'corpus.jsonl'
REMOVE_FRACTIONS = (0.1, 0.25, 0.5)
SHRINK = (0.25, 0.5, 1.0)
ADAPTIVE = (0.5, 1.0, 2.0)
PAIR = (0.5, 2.0, 8.0)
STANDARD_C = (0.01, 0.1, 1.0)
RANDOM_SEEDS = (11, 22, 33, 44, 55)


def load_rows():
    rows, _ = noise.load()
    rows = [r for r in rows if r['split'] in ('train', 'val')]
    corpus = {r['source_id']: r for r in map(json.loads, CORPUS.read_text(encoding='utf-8').splitlines())
              if r['split'] in ('train', 'val')}
    assert len(rows) == len(corpus) == 139
    for r in rows:
        assert r['text']['Original'] == corpus[r['id']]['source']
        r['text']['FewShot'] = corpus[r['id']]['rewrite']
    train = [r for r in rows if r['split'] == 'train']
    val = [r for r in rows if r['split'] == 'val']
    assert not {r['author'] for r in train} & {r['author'] for r in val}
    return train, val


def configs(state):
    """Method configurations, with fraction-based parameters converted to counts for this fit."""
    n = state.X.shape[1]
    out = [('original', 'original', None), ('calibrated_original', 'calibrated_original', None),
           ('few_shot_pipeline', 'few_shot_pipeline', None), ('few_shot_trained', 'few_shot_trained', None),
           ('minimal_pair', 'minimal_pair', None)]
    out += [(f'standard_reg_C{c}', 'standard_reg', c) for c in STANDARD_C]
    out += [(f'remove_q{q}', 'remove', int(q * n)) for q in REMOVE_FRACTIONS]
    out += [(f'random_remove_q{q}_s{s}', 'random_removal', (int(q * n), s))
            for q in REMOVE_FRACTIONS for s in RANDOM_SEEDS]
    out += [(f'shrink_s{s}', 'shrink', s) for s in SHRINK]
    out += [(f'adaptive_reg_s{s}', 'adaptive_reg', s) for s in ADAPTIVE]
    out += [(f'pair_stability_s{s}', 'pair_stability', s) for s in PAIR]
    return out


def metrics(y, p):
    y = np.asarray(y)
    pred = (np.asarray(p) >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return dict(n=int(len(y)), macro_f1=float(f1_score(y, pred, average='macro')),
                auc=float(roc_auc_score(y, p)), mcc=float(matthews_corrcoef(y, pred)),
                accuracy=float(accuracy_score(y, pred)), tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp))


def run_train_loao(train, weights=None, protect=True, families=None):
    authors = sorted({r['author'] for r in train})
    ys = fnn.y_of(train)
    table = {}
    states = {}
    for a in authors:
        fit_rows = [r for r in train if r['author'] != a]
        test_rows = [r for r in train if r['author'] == a]
        state = fnn.fit_state(fit_rows)
        states[a] = (state, test_rows)
        for name, method, param in configs(state):
            if families and not any(name.startswith(f) for f in families):
                continue
            p = fnn.predict(method, state, test_rows, param=param, weights=weights, protect=protect)
            table.setdefault(name, []).extend(zip([r['id'] for r in test_rows], p))
    scores = {}
    for name, pairs in table.items():
        ids = {i: p for i, p in pairs}
        y = [1 if r['label'] == 'Right-wing' else 0 for r in train]
        p = [ids[r['id']] for r in train]
        scores[name] = dict(metrics(y, p), per_author={a: metrics(
            [1 if r['label'] == 'Right-wing' else 0 for r in train if r['author'] == a],
            [ids[r['id']] for r in train if r['author'] == a]) for a in authors if a in {x['author'] for x in train}})
        scores[name]['_p'] = {i: float(v) for i, v in ids.items()}
    return scores


def select(scores, family_prefixes):
    cands = [k for k in scores if any(k == f or k.startswith(f) for f in family_prefixes)]
    best = max(cands, key=lambda k: (scores[k]['macro_f1'], k))
    return best


def main():
    train, val = load_rows()
    print(f'train={len(train)} dev={len(val)} authors_train={len({r["author"] for r in train})}')
    scores = run_train_loao(train)
    names = [k for k in scores]
    base = {k: {m: v for m, v in scores[k].items() if m != '_p'} for k in names}
    for k in ['original', 'calibrated_original', 'few_shot_pipeline', 'few_shot_trained', 'minimal_pair']:
        print(f'{k:28s} F1={base[k]["macro_f1"]:.3f} AUC={base[k]["auc"]:.3f} MCC={base[k]["mcc"]:.3f}')
    results = {'train_loao': base, 'selection': {}, 'dev': {}, 'ablation': {}}
    fam = {'standard_reg': 'standard_reg', 'remove': 'remove_q', 'shrink': 'shrink_s',
           'adaptive_reg': 'adaptive_reg_s', 'pair_stability': 'pair_stability_s'}
    chosen = {f: select(scores, [p]) for f, p in fam.items()}
    results['selection'] = chosen
    print('chosen on Train LOAO:', chosen)

    final_state = fnn.fit_state(train)
    dev_ids = [r['id'] for r in val]
    y_dev = [1 if r['label'] == 'Right-wing' else 0 for r in val]
    dev_scores = {}
    dev_methods = {'original': ('original', None), 'calibrated_original': ('calibrated_original', None),
                   'few_shot_pipeline': ('few_shot_pipeline', None), 'few_shot_trained': ('few_shot_trained', None),
                   'minimal_pair': ('minimal_pair', None)}
    for name, (method, param) in dev_methods.items():
        dev_scores[name] = metrics(y_dev, fnn.predict(method, final_state, val, param=param))
    for fam_name, cfg in chosen.items():
        for name, method, param in configs(final_state):
            if name == cfg:
                p = fnn.predict(method, final_state, val, param=param)
                dev_scores[f'{fam_name}:{cfg}'] = metrics(y_dev, p)
    results['dev'] = dev_scores
    for k, v in dev_scores.items():
        print(f'DEV {k:40s} F1={v["macro_f1"]:.3f} AUC={v["auc"]:.3f} MCC={v["mcc"]:.3f}')

    best_remove = chosen['remove']
    for label, kw in [('no_component_' + c, dict(weights={**{k: 1.0 for k in fnn.COMPONENTS}, c: 0.0}))
                      for c in fnn.COMPONENTS] + [('no_protection', dict(protect=False))]:
        s = run_train_loao(train, families=['remove_q'], **kw)
        results['ablation'][label] = {k: {m: v for m, v in s[k].items() if m not in ('_p', 'per_author')}
                                      for k in s if k == best_remove or k.startswith('remove_q')}
        print(f'ABL {label:26s} {best_remove} F1={results["ablation"][label][best_remove]["macro_f1"]:.3f}')

    out = HERE / 'results' / 'train_loao_and_dev_results.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')
    print('wrote', out)


if __name__ == '__main__':
    main()
