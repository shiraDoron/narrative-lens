"""Exploratory Train-only topic overlap and shortcut diagnostics.

Topic labels and the self-audit are private AI judgments. All output is
aggregate only. No weighting formula or frozen split is changed.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import f1_score, mutual_info_score, roc_auc_score

from experiments.algorithm_selection.run_corpus_confounding import load_topics, matrices, probe
from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import digest
from neutralization.noise_detection.feature_noise_v3 import _mutual_info

EXPERIMENT_ID = "EXP-TOPIC-SHORTCUT-TRAIN-001"
LABELS = ("Left-wing", "Right-wing")


def load_audit(path: Path, topic_path: Path, sources) -> list[str]:
    """Bind the AI self-audit to the exact topic artifact and source cohort."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("topic_sha256") != digest(topic_path):
        raise ValueError("Self-audit does not match the topic artifact")
    if data.get("audit_type") != (
        "same AI reviewer; self-audit; author and narrative metadata withheld; prior aggregate results known"
    ):
        raise ValueError("Expected the documented AI self-audit")
    decisions = {}
    for row in data["rows"]:
        rid, decision = row["pair_id"], row["decision"]
        if rid in decisions or decision not in {"plausible", "ambiguous", "unknown"}:
            raise ValueError("Invalid self-audit row")
        decisions[rid] = decision
    expected = {s.pair.row_id for s in sources}
    if set(decisions) != expected:
        raise ValueError("Self-audit sources must exactly match Train")
    return [decisions[s.pair.row_id] for s in sources]


def fit_supported(indices, labels, authors) -> bool:
    return all(
        sum(labels[i] == label for i in indices) >= 3
        and len({authors[i] for i in indices if labels[i] == label}) >= 2
        for label in LABELS
    )


def held_supported(indices, labels, authors) -> bool:
    return (
        all(sum(labels[i] == label for i in indices) >= 2 for label in LABELS)
        and len({authors[i] for i in indices}) >= 2
    )


def eligible_topic(indices, labels, authors) -> bool:
    return len(indices) >= 12 and fit_supported(indices, labels, authors)


def evaluate_fold(fit, held, texts, topics, labels, kinds):
    """Return scores for fixed classifiers, each fitted only on the fit rows."""
    scores = {}
    for kind, text_arm in kinds:
        x_fit, x_held = matrices(kind, fit, held, texts[text_arm], topics, [""] * len(topics))
        predicted, model = probe(x_fit, x_held, labels[fit])
        right_index = list(model.classes_).index("Right-wing")
        probability = model.predict_proba(x_held)[:, right_index]
        scores[f"{kind}|{text_arm}"] = {
            "auc": float(roc_auc_score(labels[held] == "Right-wing", probability)),
            "macro_f1": float(f1_score(labels[held], predicted, average="macro")),
        }
    return scores


def summarize(scores):
    if not scores:
        return {}
    return {
        key: {
            metric: float(np.mean([row[key][metric] for row in scores]))
            for metric in ("auc", "macro_f1")
        }
        for key in scores[0]
    }


def paired_subsets(folds, topics, audit, labels, authors, texts):
    result = {}
    for name, mask in (
        ("known_topic", topics != "unknown"),
        ("self_audit_plausible", audit == "plausible"),
    ):
        scores, used = [], set()
        held_occurrences = 0
        for fit, held in folds:
            fit, held = fit[mask[fit]], held[mask[held]]
            if not fit_supported(fit, labels, authors) or not held_supported(held, labels, authors):
                continue
            scores.append(evaluate_fold(
                fit, held, texts, topics, labels,
                (("AI topic", "Original"), ("Full text", "Original"), ("Full text", "Few-Shot")),
            ))
            used.update(held.tolist())
            held_occurrences += len(held)
        result[name] = {
            "cohort_sources": int(mask.sum()),
            "valid_folds": len(scores),
            "unique_held_sources": len(used),
            "held_source_occurrences": held_occurrences,
            "metrics": summarize(scores),
        }
    return result


def within_topics(folds, topics, labels, authors, texts, groups):
    output = {}
    for topic, indices in groups.items():
        if not eligible_topic(indices, labels, authors):
            continue
        scores, held_sources = [], set()
        for fit, held in folds:
            fit, held = fit[topics[fit] == topic], held[topics[held] == topic]
            if fit_supported(fit, labels, authors) and held_supported(held, labels, authors):
                scores.append(evaluate_fold(
                    fit, held, texts, topics, labels,
                    (("Full text", "Original"), ("Full text", "Few-Shot")),
                ))
                held_sources.update(held.tolist())
        output[topic] = {
            "sources": len(indices),
            "authors": len(set(authors[indices])),
            "valid_folds": len(scores),
            "unique_held_sources": len(held_sources),
            "metrics": summarize(scores),
        }
    return output


def topic_novelty(folds, topics, labels, authors):
    counts = Counter()
    for fit, held in folds:
        seen = set(topics[fit]) - {"unknown"}
        groups = {
            "known": np.asarray([i for i in held if topics[i] != "unknown" and topics[i] in seen]),
            "new": np.asarray([i for i in held if topics[i] != "unknown" and topics[i] not in seen]),
        }
        for key, indices in groups.items():
            counts[f"{key}_source_occurrences"] += len(indices)
            counts[f"{key}_supported_folds"] += int(held_supported(indices, labels, authors))
        counts["paired_supported_folds"] += int(all(
            held_supported(indices, labels, authors) for indices in groups.values()
        ))
    return dict(counts)


def leave_topic_out(topics, labels, authors, texts, groups):
    output = {}
    for topic, indices in groups.items():
        held = np.asarray(indices)
        if not eligible_topic(held, labels, authors):
            continue
        fit = np.flatnonzero((topics != topic) & (topics != "unknown"))
        held_authors = set(authors[held])
        author_disjoint_fit = np.asarray([i for i in fit if authors[i] not in held_authors])
        if not fit_supported(fit, labels, authors):
            continue
        known_authors = set(authors[fit])
        output[topic] = {
            "held_sources": len(held),
            "held_author_groups": len(held_authors),
            "held_sources_with_known_author": sum(authors[i] in known_authors for i in held),
            "author_disjoint_fit_supported": fit_supported(author_disjoint_fit, labels, authors),
            "metrics": evaluate_fold(
                fit, held, texts, topics, labels,
                (("Full text", "Original"), ("Full text", "Few-Shot")),
            ),
        }
    return output


def within_topic_similarity(topics, labels, authors, texts, groups):
    """Compare cross-author lexical cosine; pair observations are dependent."""
    matrix = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True).fit_transform(texts)
    cosine = (matrix @ matrix.T).toarray()
    output = {}
    for topic, indices in groups.items():
        if not eligible_topic(indices, labels, authors):
            continue
        values = defaultdict(list)
        for i, j in combinations(indices, 2):
            if authors[i] != authors[j]:
                values["same_label" if labels[i] == labels[j] else "different_label"].append(
                    float(cosine[i, j])
                )
        output[topic] = {
            name: {"pairs": len(vals), "mean_cosine": float(np.mean(vals))}
            for name, vals in values.items()
        }
    return output


def feature_topic_overlap(folds, texts, topics, labels, authors):
    """Cross-fit V3 conditional-author rankings and held-topic conditional MI.

    Compare selected features with nonselected features of identical held
    document frequencies within each label. This is descriptive, not a test of
    whether topic information is noise or whether a model used each feature.
    """
    fold_deltas, correlations, feature_counts = [], [], []
    for fit, held in folds:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        x_fit = vectorizer.fit_transform([texts[i] for i in fit])
        held = held[topics[held] != "unknown"]
        if not held_supported(held, labels, authors):
            continue
        fit_binary = (x_fit.toarray() > 0).astype(float)
        held_binary = (vectorizer.transform([texts[i] for i in held]).toarray() > 0).astype(int)
        codes = np.unique(authors[fit], return_inverse=True)[1]
        author_score = np.zeros(fit_binary.shape[1])
        for label in LABELS:
            member = labels[fit] == label
            if len(np.unique(codes[member])) > 1:
                author_score += member.mean() * _mutual_info(fit_binary[member], codes[member])
        ranks = rankdata(author_score) / len(author_score)
        frequencies = np.column_stack([
            held_binary[labels[held] == label].sum(axis=0) for label in LABELS
        ])
        valid = np.flatnonzero((frequencies.sum(axis=1) >= 2)
                               & (frequencies.sum(axis=1) < len(held)))
        selected = {i for i in valid if ranks[i] >= 0.75 and author_score[i] > 0}
        others = [i for i in valid if i not in selected]
        by_frequency = defaultdict(list)
        for i in others:
            by_frequency[tuple(frequencies[i])].append(i)
        matched = {i: by_frequency[tuple(frequencies[i])] for i in selected
                   if by_frequency[tuple(frequencies[i])]}
        if len(matched) < 3:
            continue
        needed = set(matched)
        needed.update(j for group in matched.values() for j in group)
        topic_mi = {}
        for i in needed:
            score = 0.0
            for label in LABELS:
                member = labels[held] == label
                score += member.mean() * mutual_info_score(topics[held][member], held_binary[member, i])
            topic_mi[i] = score
        deltas = [topic_mi[i] - np.mean([topic_mi[j] for j in controls])
                  for i, controls in matched.items()]
        fold_deltas.append(float(np.mean(deltas)))
        feature_counts.append(len(matched))
        if len({ranks[i] for i in needed}) > 1 and len({topic_mi[i] for i in needed}) > 1:
            correlations.append(float(spearmanr(
                [ranks[i] for i in sorted(needed)], [topic_mi[i] for i in sorted(needed)]
            ).statistic))
    return {
        "supported_folds": len(fold_deltas),
        "mean_matched_features_per_fold": float(np.mean(feature_counts)) if feature_counts else None,
        "mean_frequency_matched_conditional_mi_difference_nats": (
            float(np.mean(fold_deltas)) if fold_deltas else None
        ),
        "mean_spearman_author_rank_vs_topic_mi": float(np.mean(correlations)) if correlations else None,
    }


def run(train, manifest, topic_path, audit_path):
    sources = load_verified_sources(train, manifest)
    topics = np.asarray(load_topics(topic_path, sources))
    audit = np.asarray(load_audit(audit_path, topic_path, sources))
    if not np.array_equal(topics == "unknown", audit == "unknown"):
        raise ValueError("Unknown self-audit decisions must match unknown topics")
    authors = np.asarray([s.pair.author for s in sources])
    labels = np.asarray([s.pair.label for s in sources])
    texts = {name: [getattr(s.pair, field) for s in sources] for name, field in (
        ("Original", "original"), ("Few-Shot", "few_shot")
    )}
    index = {s.pair.row_id: i for i, s in enumerate(sources)}
    folds = [
        (np.asarray([index[s.pair.row_id] for s in fit]),
         np.asarray([index[s.pair.row_id] for s in held]))
        for fit, held in _source_folds(sources)
    ]
    if len(folds) != 24:
        raise ValueError("Expected the 24 frozen author-pair folds")
    if any(set(authors[fit]) & set(authors[held]) for fit, held in folds):
        raise ValueError("Held-author folds must not share authors with fit")
    groups = defaultdict(list)
    for i, topic in enumerate(topics):
        if topic != "unknown":
            groups[topic].append(i)
    return {
        "experiment_id": EXPERIMENT_ID,
        "scope": "verified 96-source Train only; no Development or Test",
        "self_audit_type": "same AI reviewer; blind to author and narrative metadata but aware of prior aggregate results",
        "self_audit_counts": dict(Counter(audit.tolist())),
        "eligibility_rule": (
            "Topic: >=12 sources and >=3 sources from >=2 authors per label; "
            "fit: >=3 sources from >=2 authors per label; held: >=2 sources per label and >=2 authors."
        ),
        "folds": len(folds),
        "paired_known_and_self_audited_subsets": paired_subsets(folds, topics, audit, labels, authors, texts),
        "within_topic": within_topics(folds, topics, labels, authors, texts, groups),
        "known_vs_new_topic_support": topic_novelty(folds, topics, labels, authors),
        "leave_one_topic_out": leave_topic_out(topics, labels, authors, texts, groups),
        "within_topic_cross_author_lexical_similarity": within_topic_similarity(
            topics, labels, authors, texts["Original"], groups
        ),
        "author_conditional_feature_topic_overlap": feature_topic_overlap(
            folds, texts["Original"], topics, labels, authors
        ),
        "input_sha256": {
            "train": digest(train),
            "topics_private": digest(topic_path),
            "self_audit_private": digest(audit_path),
            "execution_code": digest(Path(__file__)),
        },
        "limitations": [
            "Same-reviewer AI self-audit is not independent or human validation.",
            "AI topics are coarse, transductively defined on all blind texts, and may encode stance or author cues.",
            "Few-Shot groups use Original topic judgments; rewrite topic preservation is unverified.",
            "Small author groups, overlapping folds, dependent pairs and exploratory subgroup selection preclude causal conclusions.",
            "Leave-one-topic-out uses a taxonomy defined with held texts and may retain authors in both fit and held.",
            "Conditional mutual-information associations are biased in small samples and do not imply topic is noise.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "manifest", "topics", "audit", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Choose a fresh aggregate output")
    result = run(args.train, args.manifest, args.topics, args.audit)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{EXPERIMENT_ID}: aggregate saved to {args.out}")


if __name__ == "__main__":
    main()
