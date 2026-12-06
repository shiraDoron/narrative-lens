"""Few-Shot gain audit: per-text evidence, model comparison, threshold and calibration on Train-LOAO only.

Parameters (threshold, Platt scaling) are fit on out-of-fold Train predictions (leave-one-author-out).
Development (43 sources) is used only for evaluation. Test is never read.
"""
import json
from pathlib import Path

import joblib
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (balanced_accuracy_score, brier_score_loss, confusion_matrix,
                             f1_score, matthews_corrcoef, roc_auc_score)

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
NN = EXP / 'narrative_aware_noise' / 'local'
LABELS = ['Left-wing', 'Right-wing']
SEEDS = [7, 42, 123, 2026, 31415]
OUT = HERE / 'few_shot_gain'
OUT.mkdir(exist_ok=True)

corpus = {}
for line in (EXP / 'fixed_template_repair_20261130' / 'fs209_results' / 'corpus.jsonl').read_text(encoding='utf-8').splitlines():
    r = json.loads(line)
    if r['split'] == 'val':
        corpus[r['source_id']] = r

dev = json.loads((NN / 'noise' / 'development_predictions.json').read_text(encoding='utf-8'))
dev_rows = dev['Original']
dev_ids = [r['id'] for r in dev_rows]
truth = {r['id']: r['truth'] for r in dev_rows}
author = {r['id']: r['author'] for r in dev_rows}
y = np.array([truth[i] == 'Right-wing' for i in dev_ids]).astype(int)

loao = json.loads((NN / 'noise' / 'train_loao_predictions.json').read_text(encoding='utf-8'))
tr_p_orig = np.array([r['p_right'] for r in loao['Original']])
tr_y = np.array([r['truth'] == 'Right-wing' for r in loao['Original']]).astype(int)
tr_fs_p = np.array([r['p_right'] for r in loao['FewShot']])

# Seed check: are the five frozen models identical?
models = {(k, s): joblib.load(NN / 'models' / f'{k}-{s}.joblib') for k in ['Original', 'FewShot'] for s in SEEDS}
seed_identical = {}
for k in ['Original', 'FewShot']:
    base = models[(k, SEEDS[0])][-1]
    seed_identical[k] = all(np.array_equal(models[(k, s)][-1].coef_, base.coef_) and
                            np.array_equal(models[(k, s)][-1].intercept_, base.intercept_) for s in SEEDS)

mo = models[('Original', 7)]
mf = models[('FewShot', 7)]
vo, co = mo[0], mo[-1]
vf, cf = mf[0], mf[-1]
ri_o = list(co.classes_).index('Right-wing')
ri_f = list(cf.classes_).index('Right-wing')


def p_right(pipe, texts):
    clf = pipe[-1]
    idx = list(clf.classes_).index('Right-wing')
    return pipe.predict_proba(texts)[:, idx]


orig_txt = [corpus[i]['source'] for i in dev_ids]
rew_txt = [corpus[i]['rewrite'] for i in dev_ids]
P = {
    'Original_on_original': p_right(mo, orig_txt),
    'FewShot_on_original': p_right(mf, orig_txt),
    'Original_on_rewrite': p_right(mo, rew_txt),
    'FewShot_on_rewrite': p_right(mf, rew_txt),
}


def metrics(p, yy, thr=0.5):
    pred = (p >= thr).astype(int)
    cm = confusion_matrix(yy, pred, labels=[0, 1])
    return dict(
        threshold=round(float(thr), 4),
        roc_auc=round(float(roc_auc_score(yy, p)), 4),
        balanced_accuracy=round(float(balanced_accuracy_score(yy, pred)), 4),
        macro_f1=round(float(f1_score(yy, pred, average='macro')), 4),
        mcc=round(float(matthews_corrcoef(yy, pred)), 4),
        brier=round(float(brier_score_loss(yy, p)), 4),
        confusion_rows_true_Left_Right=cm.tolist(),
        predicted_right_rate=round(float(pred.mean()), 4),
    )


# Threshold grid: selected on Train-LOAO only.
grid = np.round(np.arange(0.30, 0.701, 0.01), 2)


def macro_f1_at(p, yy, t):
    return f1_score(yy, (p >= t).astype(int), average='macro')


loao_curve_orig = [(float(t), float(macro_f1_at(tr_p_orig, tr_y, t))) for t in grid]
best_t_orig = max(loao_curve_orig, key=lambda z: (z[1], -abs(z[0] - 0.5)))[0]
loao_curve_fs = [(float(t), float(macro_f1_at(tr_fs_p, tr_y, t))) for t in grid]
best_t_fs = max(loao_curve_fs, key=lambda z: (z[1], -abs(z[0] - 0.5)))[0]

# Platt scaling fit on Train-LOAO Original predictions only.
logit = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
platt = LogisticRegression(C=1e6).fit(logit(tr_p_orig).reshape(-1, 1), tr_y)
platt_dev = platt.predict_proba(logit(P['Original_on_original']).reshape(-1, 1))[:, 1]

# Sensitivity on Dev (reported for transparency, NOT used for selection).
dev_sens = {}
for name, p in [('Original_on_original', P['Original_on_original']), ('FewShot_on_original', P['FewShot_on_original'])]:
    dev_sens[name] = [dict(threshold=float(t), macro_f1=round(float(macro_f1_at(p, y, t)), 4),
                           predicted_right_rate=round(float((p >= t).mean()), 4)) for t in grid[::5]]

comparisons = {
    'Original_at_0.5': metrics(P['Original_on_original'], y, 0.5),
    'FewShot_at_0.5': metrics(P['FewShot_on_original'], y, 0.5),
    f'Original_at_LOAO_threshold_{best_t_orig:.2f}': metrics(P['Original_on_original'], y, best_t_orig),
    f'FewShot_at_LOAO_threshold_{best_t_fs:.2f}': metrics(P['FewShot_on_original'], y, best_t_fs),
    'Original_Platt_LOAO_fit_at_0.5': metrics(platt_dev, y, 0.5),
    'Original_on_rewrite_at_0.5': metrics(P['Original_on_rewrite'], y, 0.5),
    'FewShot_on_rewrite_at_0.5': metrics(P['FewShot_on_rewrite'], y, 0.5),
}

# Paired bootstrap of macro-F1 difference FewShot-model minus Original-model on the same original texts.
rng = np.random.default_rng(0)
diffs = []
for _ in range(2000):
    idx = rng.integers(0, len(y), len(y))
    if len(set(y[idx])) < 2:
        continue
    a = macro_f1_at(P['FewShot_on_original'][idx], y[idx], 0.5)
    b = macro_f1_at(P['Original_on_original'][idx], y[idx], 0.5)
    diffs.append(a - b)
diffs = np.array(diffs)
boot = dict(mean_diff=round(float(diffs.mean()), 4), ci95=[round(float(np.percentile(diffs, 2.5)), 4),
                                                             round(float(np.percentile(diffs, 97.5)), 4)],
            share_positive=round(float((diffs > 0).mean()), 4))

# Intercept and weight comparison.
f_o = np.array(vo.get_feature_names_out())
f_f = np.array(vf.get_feature_names_out())
coef_o = co.coef_.ravel()
coef_f = cf.coef_.ravel()
vocab_same = list(f_o) == list(f_f)
shared = sorted(set(f_o) & set(f_f))
idx_o = {f: k for k, f in enumerate(f_o)}
idx_f = {f: k for k, f in enumerate(f_f)}
a_o = np.array([coef_o[idx_o[f]] for f in shared])
a_f = np.array([coef_f[idx_f[f]] for f in shared])
corr = float(np.corrcoef(a_o, a_f)[0, 1])
top = lambda c, n=15: [(str(f_o[j]), round(float(c[j]), 3)) for j in np.argsort(c)[::-1][:n]]
bottom = lambda c, n=15: [(str(f_o[j]), round(float(c[j]), 3)) for j in np.argsort(c)[:n]]
weights = dict(
    intercept_original=round(float(co.intercept_[0]), 5),
    intercept_fewshot=round(float(cf.intercept_[0]), 5),
    vocab_identical=bool(vocab_same),
    n_features_original=int(len(coef_o)),
    n_features_fewshot=int(len(coef_f)),
    n_shared_features=len(shared),
    coef_corr_shared_features=round(corr, 4),
    mean_abs_coef_original=round(float(np.abs(coef_o).mean()), 4),
    mean_abs_coef_fewshot=round(float(np.abs(coef_f).mean()), 4),
    original_top_right=top(coef_o), original_top_left=bottom(coef_o),
    fewshot_top_right=[(str(f_f[j]), round(float(coef_f[j]), 3)) for j in np.argsort(coef_f)[::-1][:15]],
    fewshot_top_left=[(str(f_f[j]), round(float(coef_f[j]), 3)) for j in np.argsort(coef_f)[:15]],
    sign_flips_shared=int(np.sum(np.sign(a_o) != np.sign(a_f))),
)

# Per-text evidence for the six corrected texts: contribution = tfidf * coef.
six = ['creators:416802', 'creators:424723', 'creators:421849', 'creators:120040bca98a', 'creators:a0872e6fc210', 'creators:421538']
fnames_o = vo.get_feature_names_out()
evidence = {}
for i in six:
    idx = dev_ids.index(i)
    x_o = vo.transform([orig_txt[idx]])
    contrib = x_o.multiply(coef_o).toarray().ravel()
    order = np.argsort(contrib)
    evidence[i] = dict(
        truth=truth[i], author=author[i],
        p_right_original_model=round(float(P['Original_on_original'][idx]), 4),
        p_right_fewshot_model=round(float(P['FewShot_on_original'][idx]), 4),
        logit_original=round(float(co.decision_function(x_o)[0]), 4),
        logit_fewshot=round(float(cf.decision_function(vf.transform([orig_txt[idx]]))[0]), 4),
        top_right_evidence_original=[(str(fnames_o[j]), round(float(contrib[j]), 4)) for j in order[::-1][:6] if contrib[j] > 0],
        top_left_evidence_original=[(str(fnames_o[j]), round(float(contrib[j]), 4)) for j in order[:6] if contrib[j] < 0],
    )

# Author and label breakdown on originals.
by_author = {}
for a in sorted(set(author.values())):
    m = np.array([author[i] == a for i in dev_ids])
    by_author[a] = dict(n=int(m.sum()),
                        original_acc=round(float(((P['Original_on_original'][m] >= .5) == y[m]).mean()), 4),
                        fewshot_acc=round(float(((P['FewShot_on_original'][m] >= .5) == y[m]).mean()), 4))
by_label = {}
for lab, yy in [('Left-wing', 0), ('Right-wing', 1)]:
    m = y == yy
    by_label[lab] = dict(n=int(m.sum()),
                         original_acc=round(float(((P['Original_on_original'][m] >= .5) == y[m]).mean()), 4),
                         fewshot_acc=round(float(((P['FewShot_on_original'][m] >= .5) == y[m]).mean()), 4),
                         original_mean_p=round(float(P['Original_on_original'][m].mean()), 4),
                         fewshot_mean_p=round(float(P['FewShot_on_original'][m].mean()), 4))

result = dict(
    seeds=SEEDS, seed_models_identical=seed_identical,
    loao_threshold_original=best_t_orig, loao_threshold_fewshot=best_t_fs,
    loao_curve_original=[(t, round(f, 4)) for t, f in loao_curve_orig[::5]],
    dev_sensitivity=dev_sens,
    comparisons=comparisons, paired_bootstrap_macro_f1_fewshot_minus_original=boot,
    weights=weights, six_corrected_evidence=evidence,
    by_author=by_author, by_label=by_label,
    left_bias=dict(original_mean_p_right=round(float(P['Original_on_original'].mean()), 4),
                   fewshot_mean_p_right=round(float(P['FewShot_on_original'].mean()), 4)),
    dev_texts_per_probability_rows=[
        dict(id=i, author=author[i], truth=truth[i],
             p_original=round(float(P['Original_on_original'][k]), 4),
             p_fewshot=round(float(P['FewShot_on_original'][k]), 4))
        for k, i in enumerate(dev_ids)],
)
(OUT / 'few_shot_gain_results.json').write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding='utf-8')

print('seed models identical:', seed_identical)
print('LOAO threshold Original:', best_t_orig, 'FewShot:', best_t_fs)
for k, v in comparisons.items():
    print(k, {kk: vv for kk, vv in v.items() if kk != 'confusion_rows_true_Left_Right'}, v['confusion_rows_true_Left_Right'])
print('bootstrap:', boot)
print('weights:', {k: v for k, v in weights.items() if not k.endswith('top_right') and not k.endswith('top_left')})
print('left bias:', result['left_bias'])
print('by label:', by_label)
for i in six:
    print(i, evidence[i]['truth'], evidence[i]['p_right_original_model'], evidence[i]['p_right_fewshot_model'])
