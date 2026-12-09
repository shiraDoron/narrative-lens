"""Probe author and narrative information in paired Train text feature channels.

This is a closed-set diagnostic on the verified 96-source Train join only. It
stores aggregate fold scores only; no row-level predictions, texts or IDs are
written. Feature groups are operational proxies and not causally pure factors.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import spacy
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler, normalize

from experiments.algorithm_selection.run_author_representation_ablation import (
    EXPERIMENT_ID as PARENT_ID,
    SEED,
    N_SPLITS,
    _model_predictions,
    _content_matrix,
    style_features,
)
from experiments.algorithm_selection.run_contextual import load_verified_sources

EXPERIMENT_ID = "EXP-AUTHOR-CHANNEL-DIAGNOSTIC-TRAIN-001"


def _linguistic_profile(docs) -> np.ndarray:
    """POS/dependency and entity-category rates; no surface text is retained."""
    columns = ["ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "NOUN", "NUM",
               "PART", "PRON", "PROPN", "SCONJ", "VERB", "ROOT", "nsubj",
               "obj", "iobj", "obl", "advcl", "acl", "ccomp", "xcomp", "conj",
               "neg", "punct", "ent_PERSON", "ent_ORG", "ent_GPE", "ent_LOC",
               "ent_DATE", "ent_EVENT", "ent_OTHER"]
    output = []
    for doc in docs:
        counts = Counter()
        tokens = [token for token in doc if not token.is_space]
        denom = max(1, len(tokens))
        for token in tokens:
            if token.pos_ in columns:
                counts[token.pos_] += 1
            if token.dep_ in columns:
                counts[token.dep_] += 1
        for ent in doc.ents:
            key = f"ent_{ent.label_}" if f"ent_{ent.label_}" in columns else "ent_OTHER"
            counts[key] += 1
        output.append([counts[col] / denom for col in columns])
    return np.asarray(output, dtype=float)


def _entity_lexical_matrix(fit_docs, held_docs):
    fit = [" ".join(ent.text.casefold() for ent in doc.ents) for doc in fit_docs]
    held = [" ".join(ent.text.casefold() for ent in doc.ents) for doc in held_docs]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, token_pattern=r"(?u)\b\w+\b")
    try:
        x_fit = vectorizer.fit_transform(fit)
        return x_fit, vectorizer.transform(held)
    except ValueError:
        return csr_matrix((len(fit), 1)), csr_matrix((len(held), 1))


def _content_words_matrix(fit_docs, held_docs):
    def extract(docs):
        return [" ".join(token.lemma_.casefold() for token in doc
                          if token.pos_ in {"NOUN", "PROPN", "VERB", "ADJ", "ADV"}
                          and not token.is_stop and token.is_alpha) for doc in docs]
    fit, held = extract(fit_docs), extract(held_docs)
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    try:
        x_fit = vectorizer.fit_transform(fit)
        return x_fit, vectorizer.transform(held)
    except ValueError:
        return csr_matrix((len(fit), 1)), csr_matrix((len(held), 1))


def _char_matrix(fit_texts: list[str], held_texts: list[str]):
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2,
                                 sublinear_tf=True, max_features=12000)
    try:
        x_fit = vectorizer.fit_transform(fit_texts)
        return x_fit, vectorizer.transform(held_texts)
    except ValueError:
        return csr_matrix((len(fit_texts), 1)), csr_matrix((len(held_texts), 1))


def _fold_representations(fit, held, fit_idx, held_idx, arm, texts_by_arm,
                          docs_by_arm, profiles_by_arm):
    """Build feature views using only the current fold's fit partition."""
    fit_texts = [texts_by_arm[arm][i] for i in fit_idx]
    held_texts = [texts_by_arm[arm][i] for i in held_idx]
    fit_docs = [docs_by_arm[arm][i] for i in fit_idx]
    held_docs = [docs_by_arm[arm][i] for i in held_idx]

    basic_fit = np.vstack([style_features(text) for text in fit_texts])
    basic_held = np.vstack([style_features(text) for text in held_texts])
    scaler = StandardScaler().fit(basic_fit)
    basic_fit, basic_held = scaler.transform(basic_fit), scaler.transform(basic_held)

    syntax_scaler = StandardScaler().fit(profiles_by_arm[arm][fit_idx])
    syntax_fit = syntax_scaler.transform(profiles_by_arm[arm][fit_idx])
    syntax_held = syntax_scaler.transform(profiles_by_arm[arm][held_idx])
    word_fit, word_held = _content_matrix(fit_texts, held_texts)
    char_fit, char_held = _char_matrix(fit_texts, held_texts)
    noun_fit, noun_held = _content_words_matrix(fit_docs, held_docs)
    entity_fit, entity_held = _entity_lexical_matrix(fit_docs, held_docs)
    mask_fit = np.vstack([source.mask for source in fit])
    mask_held = np.vstack([source.mask for source in held])

    return {
        "All 66 style proxies": (basic_fit, basic_held),
        "Length and sentence": (basic_fit[:, [0, 1, 2, 10, 11]], basic_held[:, [0, 1, 2, 10, 11]]),
        "Function words": (basic_fit[:, 16:], basic_held[:, 16:]),
        "Punctuation and formatting": (
            basic_fit[:, [3, 4, 5, 6, 7, 8, 9, 13, 14, 15]],
            basic_held[:, [3, 4, 5, 6, 7, 8, 9, 13, 14, 15]],
        ),
        "Lexical diversity": (basic_fit[:, [12]], basic_held[:, [12]]),
        "POS and dependency profile": (syntax_fit, syntax_held),
        "Word and bigram content": (word_fit, word_held),
        "Character n-grams": (char_fit, char_held),
        "Content words only": (noun_fit, noun_held),
        "Named entities lexical": (entity_fit, entity_held),
        "Structure mask": (mask_fit, mask_held),
    }


def _record_fold_scores(representations, arm, targets, scores):
    """Fit probes for one arm and append aggregate-only fold metrics."""
    normalized_representations = {
        "Length and sentence",
        "Function words",
        "Punctuation and formatting",
        "Lexical diversity",
        "POS and dependency profile",
        "Structure mask",
    }
    for representation, (x_fit, x_held) in representations.items():
        if representation in normalized_representations:
            x_fit, x_held = normalize(csr_matrix(x_fit)), normalize(csr_matrix(x_held))
        for target, y_fit, y_held in targets:
            prediction = _model_predictions(x_fit, x_held, y_fit)
            scores[(representation, arm, target)].append({
                "accuracy": float(accuracy_score(y_held, prediction)),
                "balanced_accuracy": float(balanced_accuracy_score(y_held, prediction)),
                "macro_f1": float(f1_score(
                    y_held,
                    prediction,
                    labels=sorted(set(y_fit) | set(y_held)),
                    average="macro",
                    zero_division=0,
                )),
            })


def _summarize_fold_scores(scores):
    """Return per-arm metrics and paired Few-Shot minus Original fold deltas."""
    aggregate = {}
    for key, folds in scores.items():
        aggregate["|".join(key)] = {
            metric: float(np.mean([row[metric] for row in folds]))
            for metric in ("accuracy", "balanced_accuracy", "macro_f1")
        }
        aggregate["|".join(key)]["fold_accuracy"] = [row["accuracy"] for row in folds]

    paired_differences = {}
    for representation in {key[0] for key in scores}:
        for target in ("author", "narrative"):
            original = scores[(representation, "Original", target)]
            few_shot = scores[(representation, "Few-Shot", target)]
            delta = np.asarray([
                few_shot_row["accuracy"] - original_row["accuracy"]
                for original_row, few_shot_row in zip(original, few_shot, strict=True)
            ])
            paired_differences[f"{representation}|{target}"] = {
                "few_shot_minus_original_mean": float(np.mean(delta)),
                "fold_differences": delta.tolist(),
                "min_fold_difference": float(np.min(delta)),
                "max_fold_difference": float(np.max(delta)),
            }
    return aggregate, paired_differences


def run(train_path: Path, manifest_path: Path, model: str) -> dict:
    """Run paired author/narrative probes and return aggregate fold results."""
    nlp = spacy.load(model)
    sources = load_verified_sources(train_path, manifest_path)
    authors = np.asarray([source.pair.author for source in sources])
    labels = np.asarray([source.pair.label for source in sources])
    counts = Counter(authors)
    splitter = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    arms = ("Original", "Few-Shot")
    scores = defaultdict(list)
    fold_rows = []
    text_field = {"Original": "original", "Few-Shot": "few_shot"}
    texts_by_arm = {arm: [getattr(s.pair, text_field[arm]) for s in sources] for arm in arms}
    docs_by_arm = {arm: list(nlp.pipe(texts, batch_size=16)) for arm, texts in texts_by_arm.items()}
    profiles_by_arm = {arm: _linguistic_profile(docs) for arm, docs in docs_by_arm.items()}

    for fold, (fit_idx, held_idx) in enumerate(splitter.split(np.zeros(len(sources)), authors), 1):
        fit = [sources[i] for i in fit_idx]
        held = [sources[i] for i in held_idx]
        y_author_fit, y_author_held = authors[fit_idx], authors[held_idx]
        y_label_fit, y_label_held = labels[fit_idx], labels[held_idx]
        if set(y_author_fit) != set(authors) or set(y_author_held) != set(authors):
            raise ValueError("Every author must occur in fit and held sets")
        fold_rows.append({"fold": fold, "fit": len(fit), "held": len(held)})

        for arm in arms:
            representations = _fold_representations(
                fit, held, fit_idx, held_idx, arm, texts_by_arm, docs_by_arm, profiles_by_arm
            )
            targets = (
                ("author", y_author_fit, y_author_held),
                ("narrative", y_label_fit, y_label_held),
            )
            _record_fold_scores(representations, arm, targets, scores)

    aggregate, paired_differences = _summarize_fold_scores(scores)

    return {
        "experiment_id": EXPERIMENT_ID,
        "parent_experiment": PARENT_ID,
        "scope": "verified frozen 96-source Train only; no Dev/Test",
        "sources": len(sources),
        "authors": len(counts),
        "fold_protocol": "same five shuffled StratifiedKFold-by-author splits (seed 7) for every arm, feature family and target",
        "classifier": "LogisticRegression(C=1, class_weight=balanced, lbfgs, max_iter=1000)",
        "nlp_model": model,
        "feature_notes": [
            "Style proxies: exact operational feature groups of the prior 66-feature study, not style-pure.",
            "Content words are spaCy lemmatized NOUN/PROPN/VERB/ADJ/ADV with stop words excluded.",
            "Entity lexical arm uses spaCy NER surface spans and is sensitive to entity-recognition errors.",
            "POS/dependency rates can encode both syntax and lexical/topic mixture.",
            "Narrative labels are the existing binary labels; there is no independent topic annotation.",
        ],
        "metrics": aggregate,
        "paired_accuracy_differences": paired_differences,
        "fold_sizes": fold_rows,
        "uncertainty": "Fold ranges are reported in aggregate metrics; five folds are overlapping/dependent, so no inferential confidence interval is claimed.",
        "limitations": [
            "Closed-set author identification does not evaluate unseen authors.",
            "Author and narrative signals are entangled; topic has no independent labels in this corpus.",
            "Feature-family accuracy is not a causal decomposition or proof of semantic relevance.",
            "Only nine authors and five dependent folds; estimates are exploratory.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--model", default="en_core_web_trf")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Output path must be fresh")
    report = run(args.train, args.manifest, args.model)
    report["train_sha256"] = hashlib.sha256(args.train.read_bytes()).hexdigest()
    report["code_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"experiment_id": EXPERIMENT_ID, "metrics": report["metrics"]}, indent=2))


if __name__ == "__main__":
    main()
