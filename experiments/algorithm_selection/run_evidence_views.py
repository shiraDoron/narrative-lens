"""Compare preregistered evidence views on verified Train data only."""

from __future__ import annotations

import argparse
import json
import platform
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

from experiments.algorithm_selection.prepare_recovered_train import CONVERTED_TRAIN_SHA256
from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_corpus_confounding import load_topics, signal_text
from experiments.algorithm_selection.run_nested import _mask_predictions, digest
from experiments.algorithm_selection.run_signal import load_blind_evidence, load_roles
from neutralization.evaluation.metrics import classification_metrics
from neutralization.models.linear import fit_lr, p_right
from neutralization.semantic_protection.selective import EvidenceStatus
from neutralization.template_structure import FIELDS, POLITICAL_LABEL

EXPERIMENT_ID = "EXP-EVIDENCE-VIEWS-TRAIN-001"
PROTOCOL_COMMIT = "36f4de644bca1e4740ab8a599f81944cd9b8172b"
SEED = 7
HEADER = re.compile(
    r"(?im)^\s*(?:" + "|".join(re.escape(field) for field in FIELDS) + r")\s*:"
)


def build_views(sources, roles):
    """Make exact source-anchored views; missing roles are an explicit error."""
    rng = np.random.default_rng(SEED)
    original, signal, union, random_excerpt, geometry = [], [], [], [], []
    for source in sources:
        text = source.pair.original
        role = roles[source.pair.row_id]
        if any(role[k].status != EvidenceStatus.PRESENT or not role[k].spans
               for k in ("signal", "carrier")):
            raise ValueError("Both Signal and Carrier must be present for every source")
        selected = sorted((*role["signal"].spans, *role["carrier"].spans),
                          key=lambda span: (span.start, span.end))
        intervals = []
        for span in selected:
            if not 0 <= span.start < span.end <= len(text) or text[span.start:span.end] != span.text:
                raise ValueError("Every role span must exactly match its original")
            if intervals and span.start <= intervals[-1][1]:
                intervals[-1][1] = max(intervals[-1][1], span.end)
            else:
                intervals.append([span.start, span.end])
        one = signal_text(text, role["signal"].spans)
        both = " ".join(text[start:end] for start, end in intervals)
        if not one.strip() or not both.strip() or len(both) > len(text):
            raise ValueError("Expected nonempty, length-bounded anchored evidence")
        start = int(rng.integers(0, len(text) - len(both) + 1))
        original.append(text)
        signal.append(one)
        union.append(both)
        random_excerpt.append(text[start:start + len(both)])
        geometry.append([len(text), len(both), len(intervals), len(both) / len(text)])
    return original, signal, union, random_excerpt, np.asarray(geometry, dtype=float)


def text_matrix(blocks, fit, held):
    """Fit each independent text channel exclusively on the current fit rows."""
    train_matrices, held_matrices = [], []
    for texts in blocks:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        train_matrices.append(vectorizer.fit_transform([texts[i] for i in fit]))
        held_matrices.append(vectorizer.transform([texts[i] for i in held]))
    return hstack(train_matrices, format="csr"), hstack(held_matrices, format="csr")


def metadata_matrix(data, fit, held):
    scaler = StandardScaler().fit(data[fit])
    return scaler.transform(data[fit]), scaler.transform(data[held])


def evaluate_classification(sources, views, geometry):
    labels = np.asarray([int(s.pair.label == "Right-wing") for s in sources])
    index = {source.pair.row_id: i for i, source in enumerate(sources)}
    folds = _source_folds(sources)
    if len(folds) != 24:
        raise ValueError("Expected the 24 frozen author-pair folds")
    probabilities = defaultdict(lambda: defaultdict(list))
    fold_auc = defaultdict(list)
    field_auc = defaultdict(lambda: defaultdict(list))
    masks = np.stack([s.mask for s in sources])
    for fit_sources, held_sources in folds:
        if {s.pair.author for s in fit_sources} & {s.pair.author for s in held_sources}:
            raise ValueError("Author leakage in outer fold")
        fit = np.asarray([index[s.pair.row_id] for s in fit_sources])
        held = np.asarray([index[s.pair.row_id] for s in held_sources])
        for name, blocks in views.items():
            x_fit, x_held = text_matrix(blocks, fit, held)
            model = fit_lr(x_fit, labels[fit], C=1, seed=SEED)
            if model is None:
                raise ValueError("A narrative fit fold has only one class")
            pred = p_right(model, x_held, float(labels[fit].mean()))
            fold_auc[name].append(float(roc_auc_score(labels[held], pred)))
            for idx, value in zip(held, pred, strict=True):
                probabilities[name][int(idx)].append(float(value))
            if name in ("signal_carrier", "original_plus_signal"):
                mask_pred = _mask_predictions(x_fit, x_held, masks[fit], masks.shape[1])
                for j, field in enumerate(FIELDS):
                    if len(np.unique(masks[held, j])) == 2:
                        field_auc[name][field].append(
                            float(roc_auc_score(masks[held, j], mask_pred[:, j]))
                        )
        for name, data in (("selected_length", geometry[:, 1:2]),
                           ("extraction_geometry", geometry)):
            x_fit, x_held = metadata_matrix(data, fit, held)
            model = fit_lr(x_fit, labels[fit], C=1, seed=SEED)
            if model is None:
                raise ValueError("A narrative fit fold has only one class")
            pred = p_right(model, x_held, float(labels[fit].mean()))
            fold_auc[name].append(float(roc_auc_score(labels[held], pred)))
            for idx, value in zip(held, pred, strict=True):
                probabilities[name][int(idx)].append(float(value))
    result = {}
    for name, rows in probabilities.items():
        if set(rows) != set(range(len(sources))):
            raise ValueError("Every source must receive held-author predictions")
        pooled = np.asarray([np.mean(rows[i]) for i in range(len(sources))])
        result[name] = classification_metrics(labels, pooled)
        result[name]["mean_fold_auc"] = float(np.mean(fold_auc[name]))
        result[name]["folds"] = len(fold_auc[name])
    mask_result = {}
    for name, fields in field_auc.items():
        per_field = {field: {"mean_auc": float(np.mean(values)), "valid_folds": len(values)}
                     for field, values in fields.items()}
        mask_result[name] = {
            "mean_field_auc": float(np.mean([item["mean_auc"] for item in per_field.values()])),
            "fields_with_support": len(per_field),
            "per_field": per_field,
        }
    return result, mask_result


def closed_probes(sources, views, topics):
    authors = np.asarray([s.pair.author for s in sources])
    topics = np.asarray(topics)
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    output = {}
    for name, blocks in views.items():
        if name not in ("signal_carrier", "original_plus_signal"):
            continue
        author_acc, author_f1, topic_acc, topic_f1, topic_baseline = [], [], [], [], []
        for fit, held in folds.split(np.zeros(len(sources)), authors):
            x_fit, x_held = text_matrix(blocks, fit, held)
            model = LogisticRegression(C=1, class_weight="balanced", max_iter=1000,
                                       random_state=SEED, solver="lbfgs")
            model.fit(x_fit, authors[fit])
            predicted = model.predict(x_held)
            author_acc.append(accuracy_score(authors[held], predicted))
            author_f1.append(f1_score(authors[held], predicted, average="macro", zero_division=0))
            fit_known = topics[fit] != "unknown"
            held_known = topics[held] != "unknown"
            if len(set(topics[fit][fit_known])) < 2 or not held_known.any():
                raise ValueError("Insufficient known topics in a closed-set fold")
            model.fit(x_fit[fit_known], topics[fit][fit_known])
            predicted = model.predict(x_held[held_known])
            truth = topics[held][held_known]
            topic_acc.append(accuracy_score(truth, predicted))
            topic_f1.append(f1_score(truth, predicted, average="macro", zero_division=0))
            majority = Counter(topics[fit][fit_known]).most_common(1)[0][0]
            topic_baseline.append(float(np.mean(truth == majority)))
        output[name] = {
            "author_mean_fold_accuracy": float(np.mean(author_acc)),
            "author_mean_fold_macro_f1": float(np.mean(author_f1)),
            "topic_mean_fold_accuracy": float(np.mean(topic_acc)),
            "topic_mean_fold_macro_f1": float(np.mean(topic_f1)),
            "topic_mean_fold_majority_accuracy": float(np.mean(topic_baseline)),
            "known_topic_sources": int(np.sum(topics != "unknown")),
            "folds": 5,
        }
    return output


def run(train, manifest, evidence_path, roles_path, topics_path, historical, signal_history):
    sources = load_verified_sources(train, manifest)
    annotations = load_blind_evidence(evidence_path, sources, CONVERTED_TRAIN_SHA256)
    roles, review = load_roles(roles_path, sources, annotations, CONVERTED_TRAIN_SHA256)
    if review != "ai":
        raise ValueError("This protocol requires the frozen AI role review")
    topics = load_topics(topics_path, sources)
    original, signal, union, random_excerpt, geometry = build_views(sources, roles)
    views = {"random_excerpt": [random_excerpt]}
    skipped = {}
    if union == signal:
        skipped["signal_carrier"] = "Identical to existing AI Signal-only view on every source"
    else:
        views["signal_carrier"] = [union]
    if signal == original:
        skipped["original_plus_signal"] = "Signal view equals Original on every source"
    else:
        views["original_plus_signal"] = [original, signal]
    political = {
        "original_sources": sum(bool(POLITICAL_LABEL.search(text)) for text in original),
        "signal_sources": sum(bool(POLITICAL_LABEL.search(text)) for text in signal),
        "signal_carrier_sources": sum(bool(POLITICAL_LABEL.search(text)) for text in union),
    }
    redacted_original = [POLITICAL_LABEL.sub("", text) for text in original]
    redacted_signal = [POLITICAL_LABEL.sub("", text) for text in signal]
    redacted_union = [POLITICAL_LABEL.sub("", text) for text in union]
    if "signal_carrier" in views and redacted_union != union:
        views["signal_carrier_redacted"] = [redacted_union]
    if "original_plus_signal" in views and (
        redacted_original != original or redacted_signal != signal
    ):
        views["original_plus_signal_redacted"] = [redacted_original, redacted_signal]
    metrics, masks = evaluate_classification(sources, views, geometry)
    probes = closed_probes(sources, views, topics)
    baseline = json.loads(historical.read_text(encoding="utf-8"))["classification"]
    noise = json.loads(signal_history.read_text(encoding="utf-8"))["metrics"]["noise"]
    orig = baseline["Original"]
    random = metrics["random_excerpt"]
    gates = {}
    for arm in ("signal_carrier", "original_plus_signal"):
        if arm not in metrics:
            continue
        result = metrics[arm]
        gates[arm] = {
            "macro_f1_above_original_noise_random": bool(
                result["macro_f1"] > max(orig["macro_f1"], noise["macro_f1"], random["macro_f1"])
            ),
            "mean_auc_above_original_noise_random": bool(
                result["mean_fold_auc"] > max(orig["mean_fold_auc"], noise["mean_fold_auc"],
                                               random["mean_fold_auc"])
            ),
            "balanced_accuracy_at_least_original": bool(
                result["balanced_accuracy"] >= orig["balanced_accuracy"]
            ),
        }
    return {
        "experiment_id": EXPERIMENT_ID,
        "protocol_commit": PROTOCOL_COMMIT,
        "scope": "96 verified Train sources; no Development or Test",
        "annotation_provenance": "Blind AI source spans; not human validation",
        "classification": metrics,
        "descriptive_gates": gates,
        "mask_probe": masks,
        "closed_author_topic_probes": probes,
        "political_label_match_sources": political,
        "source_field_header_match_sources": {
            "original": sum(bool(HEADER.search(text)) for text in original),
            "signal_carrier": sum(bool(HEADER.search(text)) for text in union),
        },
        "mean_selected_fraction": float(np.mean(geometry[:, 3])),
        "skipped": skipped,
        "input_sha256": {name: digest(path) for name, path in {
            "train": train, "evidence": evidence_path, "roles": roles_path,
            "topics": topics_path, "historical": historical, "noise_history": signal_history,
            "runner": Path(__file__),
        }.items()},
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "sklearn": sklearn.__version__},
        "limitations": [
            "AI roles and topics are not independently human verified; they may encode label and author cues.",
            "Original text and Signal/Carrier excerpts can preserve words while losing relations and context.",
            "The exact-label regex and length-matched random excerpt do not remove or detect all shortcuts.",
            "Field-mask probes reflect accessibility, not causal extraction bias or full absence of information.",
            "Nine authors and overlapping folds limit independent generalization and inference.",
            "Closed-set author and topic probes do not evaluate unseen-author or unseen-topic identification.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "manifest", "evidence", "roles", "topics", "historical",
                 "signal-history", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Choose a fresh aggregate output")
    result = run(args.train, args.manifest, args.evidence, args.roles, args.topics,
                 args.historical, args.signal_history)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{EXPERIMENT_ID}: aggregate saved")


if __name__ == "__main__":
    main()
