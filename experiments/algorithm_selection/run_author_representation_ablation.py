"""Train-only, closed-set author-recovery comparison across feature blocks.

Uses the verified 96-source Train join only. The aggregate contains no source,
author, or row-level predictions. This is a diagnostic, not an unseen-author
generalization experiment and not a pure measure of style.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler, normalize

from experiments.algorithm_selection.run_contextual import load_verified_sources

SEED = 7
N_SPLITS = 5
FUNCTION_WORDS = tuple(
    "a an the and or but because although while if when however therefore also i me my we our "
    "you your they their he she it this that these those is are was were be been have has do "
    "does of to in on for with from by as at".split()
)
EXPERIMENT_ID = "EXP-AUTHOR-REPRESENTATION-ABLATION-TRAIN-001"


def style_features(text: str) -> np.ndarray:
    """Return 66 explicit surface/style proxies; none is assumed style-pure."""
    words = re.findall(r"\b\w+\b", text)
    folded = [word.casefold() for word in words]
    n_words = max(1, len(words))
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    sentence_lengths = [len(re.findall(r"\b\w+\b", part)) for part in sentences]
    moving_ttr = (
        float(np.mean([
            len(set(folded[i:i + 30])) / len(folded[i:i + 30])
            for i in range(max(1, len(folded) - 29))
        ])) if folded else 0.0
    )
    alpha_chars = sum(char.isalpha() for char in text)
    base = [
        float(len(text)), float(len(words)), float(len(words) / max(1, len(sentences))),
        float(sum(char.isupper() for char in text) / max(1, alpha_chars)),
        *[100.0 * text.count(mark) / n_words for mark in ("?", "!", ",", ";", ":", "\n")],
        float(np.mean([len(word) for word in words])) if words else 0.0,
        float(np.std(sentence_lengths)) if sentence_lengths else 0.0,
        moving_ttr,
        100.0 * len(re.findall(r"\w['’]\w", text)) / n_words,
        100.0 * text.count("...") / n_words,
        100.0 * text.count('"') / n_words,
    ]
    counts = Counter(folded)
    values = np.asarray([*base, *[100.0 * counts[word] / n_words for word in FUNCTION_WORDS]])
    if values.shape != (66,) or not np.isfinite(values).all():
        raise ValueError("Expected 66 finite style-proxy features")
    return values


def _content_matrix(fit_texts: list[str], held_texts: list[str]):
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    try:
        fit = vectorizer.fit_transform(fit_texts)
        return fit, vectorizer.transform(held_texts)
    except ValueError as exc:
        if "empty vocabulary" not in str(exc).lower() and "no terms remain" not in str(exc).lower():
            raise
        return csr_matrix((len(fit_texts), 1)), csr_matrix((len(held_texts), 1))


def _scaled_style(fit_texts: list[str], held_texts: list[str]) -> tuple[np.ndarray, np.ndarray]:
    scaler = StandardScaler()
    return (
        scaler.fit_transform(np.vstack([style_features(text) for text in fit_texts])),
        scaler.transform(np.vstack([style_features(text) for text in held_texts])),
    )


def _model_predictions(x_fit, x_held, y_fit: np.ndarray) -> np.ndarray:
    classifier = LogisticRegression(
        C=1.0, max_iter=1000, random_state=SEED, solver="lbfgs", class_weight="balanced"
    )
    classifier.fit(x_fit, y_fit)
    return classifier.predict(x_held)


def run(train_path: Path, manifest_path: Path) -> dict:
    sources = load_verified_sources(train_path, manifest_path)
    authors = np.asarray([source.pair.author for source in sources])
    author_counts = Counter(authors)
    folds = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    arms = ("Original", "Few-Shot")
    outcomes: dict[tuple[str, str], list[np.ndarray]] = defaultdict(list)
    fold_scores: dict[tuple[str, str], list[float]] = defaultdict(list)
    fold_records = []

    for fold_no, (fit_idx, held_idx) in enumerate(folds.split(np.zeros(len(sources)), authors), 1):
        fit = [sources[i] for i in fit_idx]
        held = [sources[i] for i in held_idx]
        y_fit, y_held = authors[fit_idx], authors[held_idx]
        if set(y_fit) != set(authors) or set(y_held) != set(authors):
            raise ValueError("Closed-set author diagnostic requires every author in both partitions")
        mask_fit = np.vstack([source.mask for source in fit])
        mask_held = np.vstack([source.mask for source in held])
        styles = {
            arm: _scaled_style(
                [getattr(source.pair, "original" if arm == "Original" else "few_shot") for source in fit],
                [getattr(source.pair, "original" if arm == "Original" else "few_shot") for source in held],
            ) for arm in arms
        }
        contents = {
            arm: _content_matrix(
                [getattr(source.pair, "original" if arm == "Original" else "few_shot") for source in fit],
                [getattr(source.pair, "original" if arm == "Original" else "few_shot") for source in held],
            ) for arm in arms
        }

        for arm in arms:
            style_fit, style_held = styles[arm]
            content_fit, content_held = contents[arm]
            blocks_fit = [
                normalize(csr_matrix(style_fit)),
                normalize(content_fit),
                normalize(csr_matrix(mask_fit)),
            ]
            blocks_held = [
                normalize(csr_matrix(style_held)),
                normalize(content_held),
                normalize(csr_matrix(mask_held)),
            ]
            representations = {
                "Style proxies": (style_fit, style_held),
                "Content TF-IDF": (content_fit, content_held),
                "Style + Content + Structure": (
                    hstack(blocks_fit, format="csr"), hstack(blocks_held, format="csr")
                ),
            }
            for representation, (x_fit, x_held) in representations.items():
                prediction = _model_predictions(x_fit, x_held, y_fit)
                key = (representation, arm)
                outcomes[key].append((held_idx, y_held, prediction))
                fold_scores[key].append(float(accuracy_score(y_held, prediction)))

        mask_prediction = _model_predictions(csr_matrix(mask_fit), csr_matrix(mask_held), y_fit)
        key = ("Structure mask", "Shared")
        outcomes[key].append((held_idx, y_held, mask_prediction))
        fold_scores[key].append(float(accuracy_score(y_held, mask_prediction)))
        fold_records.append({"fold": fold_no, "fit_sources": len(fit), "held_sources": len(held)})

    report = {}
    for (representation, arm), parts in outcomes.items():
        indices = np.concatenate([part[0] for part in parts])
        truth = np.concatenate([part[1] for part in parts])
        predicted = np.concatenate([part[2] for part in parts])
        order = np.argsort(indices)
        truth, predicted = truth[order], predicted[order]
        report[f"{representation}|{arm}"] = {
            "n": int(len(truth)),
            "accuracy": float(accuracy_score(truth, predicted)),
            "balanced_accuracy": float(balanced_accuracy_score(truth, predicted)),
            "macro_f1": float(f1_score(truth, predicted, labels=sorted(author_counts),
                                        average="macro", zero_division=0)),
            "mean_fold_accuracy": float(np.mean(fold_scores[(representation, arm)])),
            "std_fold_accuracy": float(np.std(fold_scores[(representation, arm)], ddof=1)),
        }

    return {
        "experiment_id": EXPERIMENT_ID,
        "scope": "Frozen 96-source Train only; no Development or Test",
        "n": len(sources),
        "author_groups": len(author_counts),
        "majority_author_accuracy": max(author_counts.values()) / len(sources),
        "folds": N_SPLITS,
        "fold_protocol": "One shared StratifiedKFold partition by author identity for every representation; each known author occurs in each fit and held partition.",
        "classifier": "LogisticRegression(C=1, class_weight=balanced, lbfgs, max_iter=1000)",
        "content_features": "Fold-fitted word/bigram TF-IDF; sublinear_tf; min_df=2.",
        "style_features": "66 explicit surface proxies (length, sentence statistics, punctuation/case, lexical diversity, contractions and function-word rates); fold-fitted StandardScaler.",
        "structure_features": "12 fixed-template field-presence indicators; constant across Original/Few-Shot arms.",
        "combined_features": "Row-L2-normalized style, content and structure blocks concatenated with equal block status; no hyperparameter selection.",
        "metrics": report,
        "fold_sizes": fold_records,
        "limitations": [
            "Closed-set author recovery is not unseen-author generalization.",
            "Style proxies can encode topic, stance, entities, responsibility and discourse; they are not style-pure.",
            "The structure block is the historical fixed-template mask, not an independently inferred author signal.",
            "Only nine author groups are available; folds and repeated texts are not independent author samples.",
            "This diagnostic does not establish that any reduction in author accuracy is causal or desirable.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Output path must be fresh")
    result = run(args.train, args.manifest)
    result["train_sha256"] = hashlib.sha256(args.train.read_bytes()).hexdigest()
    result["code_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"experiment_id": EXPERIMENT_ID, "n": result["n"],
                      "author_groups": result["author_groups"], "metrics": result["metrics"]},
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
