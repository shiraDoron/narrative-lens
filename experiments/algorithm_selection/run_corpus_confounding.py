"""Exploratory Train-only author, topic and narrative channel diagnostics.

The topic and evidence inputs are private AI annotations. Output contains
aggregate statistics only, not text, source IDs, predictions or author cells.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.stats import chi2_contingency
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

from experiments.algorithm_selection.prepare_recovered_train import CONVERTED_TRAIN_SHA256
from experiments.algorithm_selection.run_author_representation_ablation import style_features
from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import digest
from experiments.algorithm_selection.run_signal import load_blind_evidence, load_roles
from neutralization.semantic_protection.selective import EvidenceStatus

EXPERIMENT_ID = "EXP-CORPUS-CONFOUNDING-TRAIN-001"
SEED = 7
TOPICS = frozenset({
    "government", "elections", "economy", "culture", "religion", "security",
    "rights", "law", "technology", "health", "environment", "history", "unknown",
})


def load_topics(path: Path, sources) -> list[str]:
    """Validate blind annotation provenance, exact source coverage and anchors."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("train_sha256") != CONVERTED_TRAIN_SHA256
            or data.get("review") != "single AI reviewer, not human"
            or data.get("blind_to_author_fields_and_labels") is not True):
        raise ValueError("Invalid topic review provenance")
    by_id = {source.pair.row_id: source for source in sources}
    topics = {}
    for row in data["rows"]:
        rid, topic, anchor = row["pair_id"], row["topic"], row["anchor"]
        if rid not in by_id or rid in topics or topic not in TOPICS:
            raise ValueError("Invalid or duplicate topic source")
        text = by_id[rid].pair.original.replace("\n", " ")
        if (topic == "unknown") != (anchor == "") or (anchor and anchor not in text):
            raise ValueError("Topic anchor must match the original text")
        topics[rid] = topic
    if set(topics) != set(by_id):
        raise ValueError("Topic source coverage must match Train exactly")
    return [topics[source.pair.row_id] for source in sources]


def signal_text(text: str, spans) -> str:
    """Join the union of validated overlapping Signal spans in source order."""
    intervals: list[list[int]] = []
    for span in sorted(spans, key=lambda item: (item.start, item.end)):
        if intervals and span.start <= intervals[-1][1]:
            intervals[-1][1] = max(intervals[-1][1], span.end)
        else:
            intervals.append([span.start, span.end])
    return " ".join(text[start:end] for start, end in intervals)


def cramers_v(first, second) -> float:
    """Descriptive uncorrected Cramer's V; no significance test is claimed."""
    first_values, first_idx = np.unique(first, return_inverse=True)
    second_values, second_idx = np.unique(second, return_inverse=True)
    if min(len(first_values), len(second_values)) < 2:
        raise ValueError("Association requires at least two levels per variable")
    table = np.zeros((len(first_values), len(second_values)), dtype=int)
    np.add.at(table, (first_idx, second_idx), 1)
    chi2 = chi2_contingency(table, correction=False)[0]
    return float(np.sqrt(chi2 / (len(first) * (min(table.shape) - 1))))


def lexical_similarity(texts, authors, labels) -> dict:
    """Compare descriptive TF-IDF cosine over pairs; do not treat pairs as independent."""
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    matrix = vectorizer.fit_transform(texts)
    cosine = (matrix @ matrix.T).toarray()
    groups = defaultdict(list)
    for i, j in combinations(range(len(texts)), 2):
        key = ("same_author" if authors[i] == authors[j] else "different_author")
        key += "_same_label" if labels[i] == labels[j] else "_different_label"
        groups[key].append(float(cosine[i, j]))
    return {
        key: {"pairs": len(values), "mean": float(np.mean(values)),
              "median": float(np.median(values))}
        for key, values in groups.items()
    }


def matrices(kind, fit_idx, held_idx, texts, topics, evidence):
    """Fit every learned transform only on the current fit partition."""
    if kind == "Style proxies":
        train = np.vstack([style_features(texts[i]) for i in fit_idx])
        held = np.vstack([style_features(texts[i]) for i in held_idx])
        scaler = StandardScaler().fit(train)
        return scaler.transform(train), scaler.transform(held)
    if kind == "AI topic":
        def features(i):
            return {} if topics[i] == "unknown" else {topics[i]: 1}
        vectorizer = DictVectorizer()
        return (vectorizer.fit_transform([features(i) for i in fit_idx]),
                vectorizer.transform([features(i) for i in held_idx]))
    source = evidence if kind == "AI Signal spans" else texts
    stop_words = "english" if kind == "Content words" else None
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2), min_df=2, sublinear_tf=True, stop_words=stop_words
    )
    train = vectorizer.fit_transform([source[i] for i in fit_idx])
    return train, vectorizer.transform([source[i] for i in held_idx])


def probe(x_fit, x_held, y_fit):
    model = LogisticRegression(C=1, class_weight="balanced", max_iter=1000,
                               random_state=SEED, solver="lbfgs")
    model.fit(x_fit, y_fit)
    return model.predict(x_held), model


def evaluate(sources, topics, evidence):
    authors = np.asarray([s.pair.author for s in sources])
    labels = np.asarray([s.pair.label for s in sources])
    ids = {s.pair.row_id: i for i, s in enumerate(sources)}
    closed = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED).split(
        np.zeros(len(sources)), authors
    ))
    held_authors = [
        (np.asarray([ids[s.pair.row_id] for s in fit]),
         np.asarray([ids[s.pair.row_id] for s in held]))
        for fit, held in _source_folds(sources)
    ]
    if len(held_authors) != 24:
        raise ValueError("Expected 24 frozen author-pair folds")
    results = {}
    for arm, field in (("Original", "original"), ("Few-Shot", "few_shot")):
        texts = [getattr(s.pair, field) for s in sources]
        kinds = ["Style proxies", "Content words", "Full text"]
        if arm == "Original":
            kinds.extend(["AI topic", "AI Signal spans"])
        for kind in kinds:
            closed_scores, generalization = [], []
            for fit, held in closed:
                x_fit, x_held = matrices(kind, fit, held, texts, topics, evidence)
                author_pred, _ = probe(x_fit, x_held, authors[fit])
                label_pred, _ = probe(x_fit, x_held, labels[fit])
                closed_scores.append((accuracy_score(authors[held], author_pred),
                                      accuracy_score(labels[held], label_pred)))
            for fit, held in held_authors:
                if set(authors[fit]) & set(authors[held]) or len(set(labels[held])) != 2:
                    raise ValueError("Invalid held-author split")
                x_fit, x_held = matrices(kind, fit, held, texts, topics, evidence)
                predicted, model = probe(x_fit, x_held, labels[fit])
                probabilities = model.predict_proba(x_held)[:, list(model.classes_).index("Right-wing")]
                generalization.append((
                    f1_score(labels[held], predicted, average="macro"),
                    roc_auc_score(labels[held] == "Right-wing", probabilities),
                ))
            closed_mean = np.mean(closed_scores, axis=0)
            held_mean = np.mean(generalization, axis=0)
            results[f"{kind}|{arm}"] = {
                "closed_author_mean_accuracy": float(closed_mean[0]),
                "closed_narrative_mean_accuracy": float(closed_mean[1]),
                "held_author_mean_macro_f1": float(held_mean[0]),
                "held_author_mean_within_fold_auc": float(held_mean[1]),
            }
    return results


def run(train, manifest, topic_path, evidence_path, roles_path):
    sources = load_verified_sources(train, manifest)
    topics = load_topics(topic_path, sources)
    annotations = load_blind_evidence(evidence_path, sources, CONVERTED_TRAIN_SHA256)
    roles, review = load_roles(roles_path, sources, annotations, CONVERTED_TRAIN_SHA256)
    if review != "ai":
        raise ValueError("Expected the documented AI role assessments")
    evidence = []
    statuses = Counter()
    for source in sources:
        item = roles[source.pair.row_id]["signal"]
        statuses[item.status.value] += 1
        evidence.append(signal_text(source.pair.original, item.spans)
                        if item.status == EvidenceStatus.PRESENT else "")
    authors = np.asarray([s.pair.author for s in sources])
    labels = np.asarray([s.pair.label for s in sources])
    topics = np.asarray(topics)
    known = topics != "unknown"
    label_counts_by_author = defaultdict(Counter)
    for author, label in zip(authors, labels, strict=True):
        label_counts_by_author[author][label] += 1
    return {
        "experiment_id": EXPERIMENT_ID,
        "scope": "96 verified Train sources only; no Development or Test",
        "authors": len(set(authors)),
        "source_count": len(sources),
        "closed_folds": 5,
        "held_author_folds": 24,
        "majority_author_baseline": max(Counter(authors).values()) / len(sources),
        "majority_narrative_baseline": max(Counter(labels).values()) / len(sources),
        "classifier": "LogisticRegression(C=1, class_weight=balanced, seed=7); no parameter tuning",
        "closed_protocol": "five shared author-stratified source folds, with known authors in fit and held",
        "held_author_protocol": "24 shared author-pair folds; both narrative labels in every held fold",
        "representation_protocol": (
            "66 standardized surface proxies; stopword-filtered word/bigram TF-IDF; "
            "full word/bigram TF-IDF; one-hot AI topic; word/bigram TF-IDF of AI Signal spans. "
            "Vocabulary, IDF and scaling are fitted only on each fit fold."
        ),
        "topic_review": "single AI reviewer, blind to label and author fields; not human validation",
        "topic_known_sources": int(known.sum()),
        "signal_status_counts": dict(statuses),
        "signal_nonempty_sources": sum(bool(text) for text in evidence),
        "signal_mean_fraction_of_original_characters": float(np.mean([
            len(evidence[i]) / len(s.pair.original) for i, s in enumerate(sources)
        ])),
        "author_groups_with_both_labels": sum(len(counts) == 2 for counts in label_counts_by_author.values()),
        "author_label_cramers_v": cramers_v(authors, labels),
        "topic_label_cramers_v_known_only": cramers_v(topics[known], labels[known]),
        "topic_author_cramers_v_known_only": cramers_v(topics[known], authors[known]),
        "original_word_tfidf_cosine": lexical_similarity(
            [s.pair.original for s in sources], authors, labels
        ),
        "metrics": evaluate(sources, topics, evidence),
        "input_sha256": {
            "train": digest(train),
            "topics_private": digest(topic_path),
            "evidence_private": digest(evidence_path),
            "roles_private": digest(roles_path),
            "execution_code": digest(Path(__file__)),
        },
        "limitations": [
            "Exploratory fixed-C probes, not causal disentanglement or human-validated ground truth.",
            "AI topics are a single coarse subjective primary subject; unknown is an all-zero vector.",
            "The topic taxonomy was refined after seeing the blind corpus, so it is exploratory and transductive.",
            "Topic and Signal annotations refer to Original only; no Few-Shot topic or Signal probe is claimed.",
            "Content and style proxies overlap with topic, stance and author; lexical cosine is not semantic similarity.",
            "All pairs and overlapping author-held-out folds are dependent; only nine authors are available.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "manifest", "topics", "evidence", "roles", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Choose a fresh aggregate output")
    result = run(args.train, args.manifest, args.topics, args.evidence, args.roles)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{EXPERIMENT_ID}: aggregate saved to {args.out}")


if __name__ == "__main__":
    main()
