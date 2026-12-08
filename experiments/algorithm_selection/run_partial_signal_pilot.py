"""Explore conservative positive-only Signal weighting on the frozen 20 Train sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from experiments.algorithm_selection.run_contextual import SEED, STRENGTHS, _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import Source, _author_classifier, digest
from experiments.selective_neutralization.sampling import select_train_pilot
from neutralization.evaluation.metrics import classification_metrics, fixed_broken
from neutralization.models.linear import fit_lr, labels_to_binary, p_right
from neutralization.noise_detection.contextual_noise import signal_noise_weights


def _read_spans(text: str, spans: list[dict]) -> np.ndarray:
    """Mark original character positions only after validating their exact anchors."""
    mask = np.zeros(len(text), dtype=bool)
    for span in spans:
        start, end, quote = span["start"], span["end"], span["text"]
        if (type(start) is not int or type(end) is not int or not isinstance(quote, str)
                or not 0 <= start < end <= len(text) or text[start:end] != quote):
            raise ValueError("An annotation span is not anchored to the original")
        mask[start:end] = True
    return mask


def signal_features(vectorizer: TfidfVectorizer, text: str, role: dict, unknown: list[dict]) -> np.ndarray:
    """Mark a feature known only when every occurrence lies wholly inside certain Signal."""
    if (vectorizer.analyzer != "word" or vectorizer.tokenizer is not None
            or vectorizer.preprocessor is not None or vectorizer.strip_accents is not None
            or vectorizer.token_pattern != r"(?u)\b\w\w+\b" or vectorizer.ngram_range != (1, 2)):
        raise ValueError("This protocol requires the standard word unigram/bigram tokenizer")
    status, spans = role["status"], role["spans"]
    if status not in ("present", "absent", "unknown") or (status == "present") != bool(spans):
        raise ValueError("Signal status and spans are inconsistent")
    allowed = _read_spans(text, spans) & ~_read_spans(text, unknown)
    prepared = vectorizer.build_preprocessor()(text)
    if len(prepared) != len(text) or any(len(char.lower()) != 1 for char in text):
        raise ValueError("Text preprocessing must preserve original character offsets")
    tokens = list(re.finditer(vectorizer.token_pattern, prepared))
    eligible: dict[str, bool] = {}
    for start in range(len(tokens)):
        for width in (1, 2):
            if start + width > len(tokens):
                continue
            group = tokens[start:start + width]
            feature = " ".join(match.group() for match in group)
            if feature not in vectorizer.vocabulary_:
                continue
            certain = bool(allowed[group[0].start():group[-1].end()].all())
            eligible[feature] = eligible.get(feature, True) and certain
    result = np.full(len(vectorizer.vocabulary_), np.nan)
    for feature, certain in eligible.items():
        if certain:
            result[vectorizer.vocabulary_[feature]] = 1.0
    return result


def load_pilot(
    train: Path, manifest: Path, blind_dir: Path, review_sha256: str,
) -> tuple[list[Source], dict[str, dict[str, dict]]]:
    """Verify Train provenance, the canonical sample and the pinned blind AI review."""
    sources = load_verified_sources(train, manifest)
    chosen = set(select_train_pilot([(s.pair.row_id, s.pair.author) for s in sources]))
    packet_path = blind_dir / "model2_pilot_blind.json"
    packet_raw = packet_path.read_bytes()
    packet = json.loads(packet_raw)
    key = json.loads((blind_dir / "blind_id_key.json").read_text(encoding="utf-8-sig"))
    rows = packet["sources"]
    if len(rows) != 20 or len({row["blind_id"] for row in rows}) != 20:
        raise ValueError("Expected 20 unique blind source IDs")
    by_id = {s.pair.row_id: s for s in sources}
    if {key[row["blind_id"]] for row in rows} != chosen:
        raise ValueError("Blind packet does not match the canonical Train pilot")
    for row in rows:
        if row["text"] != by_id[key[row["blind_id"]]].pair.original:
            raise ValueError("Blind packet text differs from the verified Train source")

    review_path = blind_dir / "model2_pilot_anchored.json"
    if digest(review_path) != review_sha256:
        raise ValueError("Review differs from its pre-run fingerprint")
    packet_hash = hashlib.sha256(packet_raw).hexdigest()
    expected_blind = {row["blind_id"] for row in rows}
    reviews: dict[str, dict[str, dict]] = {}
    review = json.loads(review_path.read_text(encoding="utf-8-sig"))
    if (review.get("review_type") != "ai" or not review.get("reviewer")
            or review.get("blind_to_source_labels_and_predictions") is not True
            or review.get("source_packet_sha256") != packet_hash):
        raise ValueError("Expected a declared blind AI review bound to the packet")
    items = review["sources"]
    if len(items) != 20 or len({r["blind_id"] for r in items}) != 20 or {r["blind_id"] for r in items} != expected_blind:
        raise ValueError("Review does not exactly cover the canonical pilot")
    reviews["AI_signal"] = {}
    for item in items:
        unknown = item["unknown"]["spans"]
        original = by_id[key[item["blind_id"]]].pair.original
        _read_spans(original, item["signal"]["spans"])
        _read_spans(original, unknown)
        reviews["AI_signal"][key[item["blind_id"]]] = {"signal": item["signal"], "unknown": unknown}
    return [s for s in sources if s.pair.row_id in chosen], reviews


class Pilot:
    """Cache fold-local TF-IDF and review masks; never persist source-level outputs."""

    def __init__(self, sources: list[Source], reviews: dict[str, dict[str, dict]]) -> None:
        self.sources = {s.pair.row_id: s for s in sources}
        self.reviews = reviews

    @lru_cache(maxsize=256)
    def matrices(self, fit_ids: tuple[str, ...], held_ids: tuple[str, ...]) -> tuple:
        fit = [self.sources[rid] for rid in fit_ids]
        held = [self.sources[rid] for rid in held_ids]
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        x = vectorizer.fit_transform([s.pair.original for s in fit]).toarray()
        xt = vectorizer.transform([s.pair.original for s in held]).toarray()
        masks = {}
        for reviewer, records in self.reviews.items():
            def signals(group: list[Source]) -> np.ndarray:
                return np.stack([signal_features(vectorizer, s.pair.original, records[s.pair.row_id]["signal"],
                                                 records[s.pair.row_id]["unknown"]) for s in group])
            masks[reviewer] = (signals(fit), signals(held))
        y = labels_to_binary([s.pair.label for s in fit])
        return x, xt, y, masks

    def predict(self, fit: list[Source], held: list[Source], reviewer: str, beta: float) -> tuple:
        fit_ids = tuple(s.pair.row_id for s in fit)
        held_ids = tuple(s.pair.row_id for s in held)
        x, xt, y, masks = self.matrices(fit_ids, held_ids)
        q, qt = masks[reviewer]
        w = signal_noise_weights(np.zeros_like(x), q, 0.0, beta)
        wt = signal_noise_weights(np.zeros_like(xt), qt, 0.0, beta)
        model = fit_lr(x * w, y, seed=SEED)
        if model is None:
            raise ValueError("Fit partition must contain both narrative labels")
        return p_right(model, xt * wt, float(y.mean())), model, wt

    def select(self, fit: list[Source], reviewer: str) -> float:
        labels: list[int] = []
        predictions: dict[float, list[float]] = defaultdict(list)
        for inner_fit, held in _source_folds(fit):
            labels.extend(labels_to_binary([s.pair.label for s in held]).tolist())
            for beta in STRENGTHS:
                predictions[beta].extend(self.predict(inner_fit, held, reviewer, beta)[0])
        if not labels:
            raise ValueError("No valid inner folds")
        def rank(beta: float) -> tuple[float, float, float]:
            m = classification_metrics(np.asarray(labels), np.asarray(predictions[beta]))
            return round(m["macro_f1"], 12), -m["brier"], -beta
        return max(STRENGTHS, key=rank)

    def author_probe(self, sources: list[Source]) -> dict:
        authors = np.asarray([s.pair.author for s in sources])
        _, counts = np.unique(authors, return_counts=True)
        if len(counts) < 2 or np.any(counts < 2):
            raise ValueError("Closed-set author probe requires at least two sources per author")
        predictions = defaultdict(list)
        actual = []
        for train_i, test_i in StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED).split(
                np.zeros(len(sources)), authors):
            fit, held = [sources[i] for i in train_i], [sources[i] for i in test_i]
            x, xt, _, masks = self.matrices(tuple(s.pair.row_id for s in fit),
                                            tuple(s.pair.row_id for s in held))
            fit_authors, held_authors = authors[train_i], authors[test_i]
            actual.extend(held_authors.tolist())
            variants = {"Original": (x, xt)}
            for reviewer, (q, qt) in masks.items():
                variants[reviewer] = (x * signal_noise_weights(np.zeros_like(x), q, 0, 0.5),
                                      xt * signal_noise_weights(np.zeros_like(xt), qt, 0, 0.5))
            for name, (fit_x, held_x) in variants.items():
                _, predicted = _author_classifier(fit_x, held_x, fit_authors, held_authors)
                predictions[name].extend(predicted.tolist())
        return {name: {"accuracy": float(accuracy_score(actual, predicted)),
                       "macro_f1": float(f1_score(actual, predicted, average="macro", zero_division=0))}
                for name, predicted in predictions.items()}

    def evaluate(self, sources: list[Source]) -> dict:
        """Return aggregate nested held-author results and explicit intervention coverage."""
        pooled = {name: defaultdict(list) for name in ("Original", *self.reviews)}
        auc = defaultdict(list)
        choices = {name: Counter() for name in self.reviews}
        labels: dict[str, int] = {}
        diagnostics = {name: defaultdict(float) for name in self.reviews}
        folds = _source_folds(sources)
        for index, (fit, held) in enumerate(folds):
            fit_ids = tuple(s.pair.row_id for s in fit)
            held_ids = tuple(s.pair.row_id for s in held)
            x, xt, yfit, _ = self.matrices(fit_ids, held_ids)
            baseline = fit_lr(x, yfit, seed=SEED)
            if baseline is None:
                raise ValueError("Fit partition must contain both narrative labels")
            original = p_right(baseline, xt, float(yfit.mean()))
            y = labels_to_binary([s.pair.label for s in held])
            fold_predictions = {"Original": original}
            for name in self.reviews:
                beta = self.select(fit, name)
                choices[name][str(beta)] += 1
                p, model, weights = self.predict(fit, held, name, beta)
                fold_predictions[name] = p
                diag = diagnostics[name]
                active = xt != 0
                changed = (weights != 1) & active
                diag["present_feature_occurrences"] += int(active.sum())
                diag["enhanced_feature_occurrences"] += int(changed.sum())
                diag["held_source_fold_occurrences"] += len(held)
                diag["enhanced_source_fold_occurrences"] += int(changed.any(axis=1).sum())
                diag["probability_shift_no_refit_sum"] += float(np.abs(
                    p_right(baseline, xt * weights, float(yfit.mean())) - original).sum())
                diag["probability_shift_refit_sum"] += float(np.abs(p - original).sum())
                base_norm = float(np.linalg.norm(baseline.coef_[0]))
                if base_norm > 0:
                    diag["relative_effective_coefficient_l2_sum"] += float(
                        (np.linalg.norm(weights * model.coef_[0] - baseline.coef_[0], axis=1) / base_norm).sum())
                    diag["coefficient_valid_occurrences"] += len(held)
            for name, probabilities in fold_predictions.items():
                auc[name].append(float(roc_auc_score(y, probabilities)))
                for source, label, probability in zip(held, y, probabilities, strict=True):
                    labels[source.pair.row_id] = int(label)
                    pooled[name][source.pair.row_id].append(float(probability))
            print(f"Completed pilot fold {index + 1}/{len(folds)}", flush=True)
        ids = sorted(labels)
        y = np.asarray([labels[rid] for rid in ids])
        averages = {name: np.asarray([np.mean(rows[rid]) for rid in ids]) for name, rows in pooled.items()}
        metrics = {}
        for name, probability in averages.items():
            metrics[name] = classification_metrics(y, probability)
            metrics[name]["mean_fold_auc"] = float(np.mean(auc[name]))
            metrics[name].update(fixed_broken(y, probability, averages["Original"]))
            if name in choices:
                metrics[name]["selected_beta_counts"] = dict(choices[name])
                d = diagnostics[name]
                metrics[name]["diagnostics"] = {
                    "enhanced_present_feature_fraction": d["enhanced_feature_occurrences"] / d["present_feature_occurrences"],
                    "enhanced_source_fold_fraction": d["enhanced_source_fold_occurrences"] / d["held_source_fold_occurrences"],
                    "mean_probability_shift_no_refit": d["probability_shift_no_refit_sum"] / d["held_source_fold_occurrences"],
                    "mean_probability_shift_after_refit": d["probability_shift_refit_sum"] / d["held_source_fold_occurrences"],
                    "relative_effective_coefficient_l2_change": (
                        d["relative_effective_coefficient_l2_sum"] / d["coefficient_valid_occurrences"]
                        if d["coefficient_valid_occurrences"] else None),
                }
        return {
            "experiment_id": "EXP-PARTIAL-SIGNAL-020", "scope": "canonical 20 Train sources only",
            "outer_folds": len(folds), "seed": SEED, "metrics": metrics,
            "closed_set_author_probe_beta_0_5": self.author_probe(sources),
            "not_estimable": {
                "contextual_noise_and_noise_only": "All features protected; no attenuation is permitted.",
                "combined": "Identical to Signal because permitted attenuation is zero.",
                "carrier_constraint": (
                    "Not evaluated. The floor cannot bind, but unknown carrier may trigger abstention."
                ),
                "matched_random": "Degenerate: eligible positive features all receive the same weight.",
                "l2_renormalization": "Not used: it would also rescale unknown features.",
                "narrative_preservation_and_noise": "No independent human reference or complete facet evidence.",
                "reviewer_sensitivity": "Only one AI review covers the canonical 20-source sample.",
            },
            "software": {"python": platform.python_version(), "numpy": np.__version__,
                         "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--blind-dir", type=Path, required=True)
    parser.add_argument("--review-sha256", required=True, help="Pre-run SHA-256 of the AI review")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    private = (Path(__file__).resolve().parents[2] / "local").resolve()
    if not args.out.resolve().is_relative_to(private):
        raise ValueError("Output must be under the ignored local directory")
    if args.out.exists():
        raise FileExistsError("Output already exists")
    sources, reviews = load_pilot(args.train, args.manifest, args.blind_dir, args.review_sha256)
    result = Pilot(sources, reviews).evaluate(sources)
    result["train_sha256"] = digest(args.train)
    result["review_sha256"] = args.review_sha256
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate result written to the private local path.")


if __name__ == "__main__":
    main()
