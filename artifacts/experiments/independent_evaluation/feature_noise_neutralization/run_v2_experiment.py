"""Train-only Leave-One-Author-Out selection for feature_noise_v2, then one Development scoring.

Protocol:
1. Train LOAO (9 authors). Each outer fold builds feature state from the other 8 authors only
   (inner LOAO inside fit_state gives the out-of-fold predictions used for thresholds, Platt
   calibration, error contributions and stability).
2. Within each method group, the parameter is chosen by mean Train-LOAO macro-F1 at threshold 0.5.
   The overall noise winner is the best group by the same criterion.
3. Development (historical, 4 authors) is scored once, after fitting on all Train rows, for the
   Train-selected configurations only.
Test rows are dropped immediately after loading and are never used.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import (balanced_accuracy_score, brier_score_loss, confusion_matrix, f1_score,
                             matthews_corrcoef, roc_auc_score)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'narrative_aware_noise'))
import noise  # noqa: E402
import feature_noise_v2 as v2  # noqa: E402

CORPUS = noise.OLD / 'fs209_results' / 'corpus.jsonl'
SEEDS = (11, 22, 33, 44, 55)
RIGHT = 'Right-wing'
NOISE_PARAMS = {
    'hard_remove': (0.1, 0.25, 0.5),
    'soft_weight': (0.25, 0.5, 1.0),
    'adaptive_reg': (0.5, 1.0, 2.0),
    'error_penalty': (1.0, 3.0),
    'pair_stability': (0.5, 2.0, 8.0),
}
SCORE_DEPENDENT = ('hard_remove', 'soft_weight', 'adaptive_reg')
SCORES = ('mean', 'cond_mean', 'geo')
ABLATIONS = {
    'full': {},
    'no_author': {'weights': {'author': 0.0}},
    'no_pair': {'weights': {'pair': 0.0}},
    'no_unstable': {'weights': {'unstable': 0.0}},
    'no_error': {'weights': {'error': 0.0}},
    'no_protection': {'protect': 'none'},
}


def load_rows():
    rows, _ = noise.load()
    # Test rows are dropped here and never read further.
    rows = [r for r in rows if r['split'] in ('train', 'val')]
    corpus = {}
    for line in CORPUS.read_text(encoding='utf-8').splitlines():
        r = json.loads(line)
        if r['split'] in ('train', 'val'):
            corpus[r['source_id']] = r
    assert len(rows) == len(corpus) == 139
    for r in rows:
        assert r['text']['Original'] == corpus[r['id']]['source']
        r['text']['FewShot'] = corpus[r['id']]['rewrite']
    train = [r for r in rows if r['split'] == 'train']
    val = [r for r in rows if r['split'] == 'val']
    assert not {r['author'] for r in train} & {r['author'] for r in val}
    return train, val


def build_grid():
    grid = []

    def add(name, group, fam, method, param=None, **kw):
        grid.append(dict(name=name, group=group, fam=fam, cfg=dict(method=method, param=param, **kw)))

    for m in ('original', 'calibrated_original', 'original_thr', 'few_shot_pipeline',
              'few_shot_trained', 'few_shot_separate_vec', 'minimal_pair'):
        add(m, m, m, m)
    for mu in (0.1, 1.0, 10.0):
        add(f'counterfactual_mu{mu}', 'counterfactual', f'counterfactual_mu{mu}', 'counterfactual', mu)
    for c in (0.01, 0.1, 1.0):
        add(f'standard_reg_C{c}', 'standard_reg', f'standard_reg_C{c}', 'standard_reg', c)
    for p in (0.1, 0.25, 0.5):
        add(f'top_weight_removal_p{p}', 'top_weight_removal', f'top_weight_removal_p{p}',
            'top_weight_removal', p)
    for q in (0.1, 0.25, 0.5):
        for s in SEEDS:
            add(f'random_removal_q{q}_s{s}', 'random_removal', f'random_removal_q{q}',
                'random_removal', (q, s))
    for s in SEEDS:
        add(f'random_reweight_s{s}', 'random_reweight', 'random_reweight', 'random_reweight', (0.5, s))
    for method, params in NOISE_PARAMS.items():
        scores = SCORES if method in SCORE_DEPENDENT else ('mean',)
        for score in scores:
            for p in params:
                label = f'{method}|{score}'
                add(f'{label}|p{p}', label, f'{label}|p{p}', method, p, score=score)
    return grid


def run_loao(train, grid):
    preds = {g['name']: {} for g in grid}
    for held in sorted({r['author'] for r in train}):
        fit_rows = [r for r in train if r['author'] != held]
        test_rows = [r for r in train if r['author'] == held]
        state = v2.fit_state(fit_rows)
        for g in grid:
            p = v2.predict(state, test_rows, g['cfg'])
            for r, v in zip(test_rows, p):
                preds[g['name']][r['id']] = float(v)
    return preds


def metrics(rows, pmap, ref=None):
    y = np.array([int(r['label'] == RIGHT) for r in rows])
    p = np.array([pmap[r['id']] for r in rows])
    pred = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    out = dict(
        n=int(len(y)), macro_f1=float(f1_score(y, pred, average='macro', zero_division=0)),
        balanced_acc=float(balanced_accuracy_score(y, pred)), mcc=float(matthews_corrcoef(y, pred)),
        accuracy=float((pred == y).mean()),
        auc=float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None,
        brier=float(brier_score_loss(y, p)), tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp),
    )
    if ref is not None:
        ref_pred = (np.array([ref[r['id']] for r in rows]) >= 0.5).astype(int)
        out['fixed_vs_ref'] = int(((ref_pred != y) & (pred == y)).sum())
        out['broken_vs_ref'] = int(((ref_pred == y) & (pred != y)).sum())
    return out


def per_author(rows, pmap):
    res = {}
    for a in sorted({r['author'] for r in rows}):
        sub = [r for r in rows if r['author'] == a]
        y = [int(r['label'] == RIGHT) for r in sub]
        pred = [int(pmap[r['id']] >= 0.5) for r in sub]
        res[a] = dict(n=len(sub), label=sub[0]['label'] if len({r['label'] for r in sub}) == 1 else 'mixed',
                      acc=float(np.mean([int(a_ == b) for a_, b in zip(y, pred)])))
    return res


def select(grid, per_name_metrics):
    groups = {}
    for g in grid:
        groups.setdefault(g['group'], {}).setdefault(g['fam'], []).append(g['name'])
    chosen = {}
    for group, fams in groups.items():
        best_fam = max(fams, key=lambda f: (np.mean([per_name_metrics[n]['macro_f1'] for n in fams[f]]), f))
        chosen[group] = dict(fam=best_fam, names=fams[best_fam],
                             macro_f1=float(np.mean([per_name_metrics[n]['macro_f1'] for n in fams[best_fam]])))
    return chosen


def main():
    t0 = time.time()
    train, val = load_rows()
    print(f'train={len(train)} authors={len({r["author"] for r in train})} dev={len(val)}')
    grid = build_grid()
    preds = run_loao(train, grid)
    print(f'LOAO done in {time.time() - t0:.0f}s, configs={len(grid)}')

    per_name = {n: metrics(train, p, ref=preds['original']) for n, p in preds.items()}
    chosen = select(grid, per_name)
    noise_groups = [g for g in chosen if g.split('|')[0] in NOISE_PARAMS]
    winner_group = max(noise_groups, key=lambda g: chosen[g]['macro_f1'])
    winner_fam = chosen[winner_group]['fam']
    winner_cfg = next(g['cfg'] for g in grid if g['fam'] == winner_fam)

    print('\nTRAIN LOAO (pooled, threshold 0.5; fixed_vs_ref/broken_vs_ref relative to Original)')
    for name in ['original', 'calibrated_original', 'original_thr', 'few_shot_pipeline', 'few_shot_trained',
                 'few_shot_separate_vec', 'minimal_pair']:
        m = per_name[name]
        print(f'{name:24s} F1={m["macro_f1"]:.3f} AUC={m["auc"]:.3f} MCC={m["mcc"]:.3f} '
              f'BA={m["balanced_acc"]:.3f} Brier={m["brier"]:.3f} acc={m["accuracy"]:.3f}')
    print('\nFAMILY WINNERS (by mean Train-LOAO macro-F1; random = mean over seeds)')
    for group, c in sorted(chosen.items(), key=lambda kv: -kv[1]['macro_f1']):
        print(f'{group:36s} F1={c["macro_f1"]:.3f} {c["fam"]}')
    print(f'\nOVERALL NOISE WINNER (Train only): {winner_fam}')

    ablation = {}
    abl_grid = []
    for label, extra in ABLATIONS.items():
        cfg = dict(winner_cfg, **extra)
        abl_grid.append(dict(name=label, group=label, fam=label, cfg=cfg))
    abl_preds = run_loao(train, abl_grid)
    for g in abl_grid:
        ablation[g['name']] = metrics(train, abl_preds[g['name']], ref=preds['original'])
        m = ablation[g['name']]
        print(f'ABL {g["name"]:16s} F1={m["macro_f1"]:.3f} AUC={m["auc"]:.3f} MCC={m["mcc"]:.3f} '
              f'fixed={m["fixed_vs_ref"]} broken={m["broken_vs_ref"]}')

    final = v2.fit_state(train)
    dev_metrics = {}
    dev_cfgs = {name: next(g['cfg'] for g in grid if g['name'] == name)
                for name in ['original', 'calibrated_original', 'original_thr', 'few_shot_pipeline',
                             'few_shot_trained', 'few_shot_separate_vec', 'minimal_pair']}
    for c in chosen.values():
        for name in c['names']:
            dev_cfgs[name] = next(g['cfg'] for g in grid if g['name'] == name)
    dev_cfgs['WINNER_' + winner_fam] = winner_cfg
    dev_preds = {}
    for name, cfg in dev_cfgs.items():
        dev_preds[name] = dict(zip([r['id'] for r in val], map(float, v2.predict(final, val, cfg))))
    dev_orig = dev_preds['original']
    dev_result = {}
    for name in dev_cfgs:
        dev_result[name] = metrics(val, dev_preds[name], ref=dev_orig)
        dev_result[name]['per_author'] = per_author(val, dev_preds[name])
    print('\nDEV (scored once, Train-selected configs)')
    for name in dev_cfgs:
        m = dev_result[name]
        print(f'{name[:60]:60s} F1={m["macro_f1"]:.3f} AUC={m["auc"]:.3f} MCC={m["mcc"]:.3f} '
              f'Brier={m["brier"]:.3f} fixed={m["fixed_vs_ref"]} broken={m["broken_vs_ref"]}')

    out = HERE / 'results' / 'v2_train_loao_and_dev.json'
    out.parent.mkdir(exist_ok=True)
    payload = dict(
        protocol='Train LOAO selection (9 authors) -> single Development scoring; Test never used',
        train_loao=per_name,
        chosen=chosen, winner={'family': winner_fam, 'cfg': {k: v for k, v in winner_cfg.items()}},
        ablation_train=ablation, dev=dev_result, seeds_note='liblinear is deterministic; only random '
        'removal and reweighting vary by seed',
        elapsed_s=round(time.time() - t0),
    )
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    print('wrote', out)


if __name__ == '__main__':
    main()
