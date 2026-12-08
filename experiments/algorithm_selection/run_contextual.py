"""Compare contextual weighting and historical feature-noise baselines on verified Train only.

Evidence and results are local-only. This runner does not assess textual preservation.
"""

from __future__ import annotations

import argparse
import json
import platform
from collections import defaultdict
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.metrics import roc_auc_score

from artifacts.experiments.independent_evaluation.feature_noise_neutralization import (
    feature_noise_neutralization as v1,
    feature_noise_v2 as v2,
)
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold

from experiments.algorithm_selection.prepare_recovered_train import (
    CONVERTED_TRAIN_SHA256, RECOVERED_TRAIN_SHA256, RECOVERY_COMMIT,
)
from experiments.algorithm_selection.run_nested import (
    Source, _author_classifier, _mask_predictions, _text_set, digest, load_sources,
)
from neutralization.data.loader import Pair, leave_pair_of_authors_out_folds
from neutralization.evaluation.metrics import classification_metrics
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS,
    attenuation,
    contextual_noise,
    evidence_importance,
    structural_association,
)
from neutralization.noise_detection.feature_noise_v3 import build_state, predict_proba
from neutralization.semantic_protection.selective import Evidence, EvidenceStatus, Facet, Span, protected_evidence

TRAIN_SHA256 = "02b4b7273d2e9a82e2e1daaaf70040c680cad496eeb6c81daa6cd1e63fbd8ae2"
SEED = 7
STRENGTHS = (0.0, 0.5, 1.0)


def load_verified_sources(path: Path, manifest: Path) -> list[Source]:
    """Require the independently recorded Train fingerprint before opening the input."""
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    fingerprint = meta.get("train_only_output_sha256")
    if (meta.get("split") != "train" or meta.get("sources") != 96
            or fingerprint not in (TRAIN_SHA256, CONVERTED_TRAIN_SHA256)):
        raise ValueError("Manifest is not for the frozen Train-only join")
    if fingerprint == CONVERTED_TRAIN_SHA256 and (
        meta.get("recovered_train_sha256") != RECOVERED_TRAIN_SHA256
        or meta.get("recovery_commit") != RECOVERY_COMMIT
    ):
        raise ValueError("Recovered Train provenance does not match the verified conversion")
    if digest(path) != fingerprint:
        raise ValueError("Train-only join does not match the recorded fingerprint")
    sources = load_sources(path, manifest)
    if any(not s.pair.author.strip() or not s.pair.original.strip()
           or not s.pair.few_shot.strip() for s in sources):
        raise ValueError("Each Train source needs an author, original and rewrite")
    return sources


def load_evidence(path: Path, sources: list[Source],
                  train_sha256: str = TRAIN_SHA256) -> dict[str, dict[Facet, Evidence]]:
    """Load blind evidence annotations, verifying source alignment and anchored spans later.

    The producer must supply exactly one record per source. An unknown facet
    protects that entire document; an absent facet is an explicit assessment.
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("train_sha256") != train_sha256:
        raise ValueError("Evidence is not bound to the frozen Train join")
    if payload.get("review_type") not in ("ai", "human"):
        raise ValueError("Declare the evidence review type as ai or human")
    if payload.get("blind_to_classifier_predictions") is not True:
        raise ValueError("Evidence must be annotated without classifier predictions")
    annotations: dict[str, dict[Facet, Evidence]] = {}
    texts = {source.pair.row_id: source.pair.original for source in sources}
    for row in payload["sources"]:
        rid = row["pair_id"]
        if rid in annotations:
            raise ValueError("Duplicate evidence source")
        facets = row["facets"]
        if set(facets) != {facet.value for facet in Facet}:
            raise ValueError("Each source requires all narrative facets")
        annotation = {}
        for facet in Facet:
            item = facets[facet.value]
            annotation[facet] = Evidence(
                EvidenceStatus(item["status"]),
                tuple(Span(span["start"], span["end"], span["text"])
                      for span in item.get("spans", [])),
            )
        if rid not in texts:
            raise ValueError("Evidence IDs do not exactly match the Train join")
        protected_evidence(texts[rid], annotation)
        annotations[rid] = annotation
    if set(annotations) != {source.pair.row_id for source in sources}:
        raise ValueError("Evidence IDs do not exactly match the Train join")
    return annotations


def _rows(sources: list[Source]) -> list[dict]:
    return [{"label": s.pair.label, "author": s.pair.author,
             "text": {"Original": s.pair.original, "FewShot": s.pair.few_shot}}
            for s in sources]


def _importance(state, sources: list[Source], annotations: dict[str, dict[Facet, Evidence]]) -> np.ndarray:
    return evidence_importance(state.vectorizer, [s.pair.original for s in sources],
                               [annotations[s.pair.row_id] for s in sources])


def matched_random_noise(noise: np.ndarray, importance: np.ndarray, x: np.ndarray,
                         seed: int = SEED) -> np.ndarray:
    """Shuffle attenuation among present, unprotected features within each document."""
    if noise.shape != importance.shape or noise.shape != x.shape:
        raise ValueError("Noise, importance and representation must align")
    rng = np.random.default_rng(seed)
    result = np.zeros_like(noise)
    for i in range(len(x)):
        eligible = np.flatnonzero((x[i] != 0) & (importance[i] == 0))
        result[i, eligible] = rng.permutation(noise[i, eligible])
    return result


def contextual_grid() -> list[tuple[str, dict[str, float], float]]:
    """Finite preregistered simplex grid; zero is the no-neutralization option."""
    weight_sets = {"full@balanced": {name: 1.0 for name in COMPONENTS}}
    for selected in COMPONENTS:
        weight_sets[f"full@{selected}"] = {
            name: float(name == selected) for name in COMPONENTS
        }
    for excluded in COMPONENTS:
        weight_sets[f"without_{excluded}"] = {
            name: float(name != excluded) for name in COMPONENTS
        }
    return [(name, weights, strength) for name, weights in weight_sets.items()
            for strength in STRENGTHS]


def split_predictions(fit: list[Source], held: list[Source],
                      annotations: dict[str, dict[Facet, Evidence]],
                      diagnostics: dict[str, dict[str, float]] | None = None,
                      probe_data: dict[str, tuple[np.ndarray, np.ndarray]] | None = None,
                      probe_candidates: set[str] | None = None,
                      *, shared_author_probe: bool = False) -> dict[str, np.ndarray]:
    """Fit every feature statistic on fit authors and predict held authors once."""
    if not shared_author_probe and {s.pair.author for s in fit} & {s.pair.author for s in held}:
        raise ValueError("Fit and held authors must be disjoint")
    train = _text_set(fit)
    test = _text_set(held)
    state = build_state(train, seed=SEED)
    components = {name: state.components[name] for name in COMPONENTS if name != "structure"}
    components["structure"] = structural_association(
        (state.X > 0).astype(int), np.stack([s.mask for s in fit])
    )
    train_importance = _importance(state, fit, annotations)
    held_importance = _importance(state, held, annotations)
    held_x = state.vectorizer.transform(test.original).toarray()
    if probe_data is not None and probe_candidates is not None and "Original" in probe_candidates:
        probe_data["Original"] = (state.X, held_x)
    result = {
        "Original": predict_proba(state, {"method": "original"}, test),
        "Few-Shot": predict_proba(state, {"method": "few_shot"}, test),
    }
    old1, old2 = v1.fit_state(_rows(fit), seed=SEED), v2.fit_state(_rows(fit), seed=SEED)
    for strength in STRENGTHS:
        result[f"V1:{strength}"] = v1.predict("shrink", old1, _rows(held), param=strength)
        result[f"V2:{strength}"] = v2.predict(old2, _rows(held), {"method": "soft_weight", "param": strength})
        result[f"V3:{strength}"] = predict_proba(state, {"method": "soft_weight", "param": strength}, test)
    for name, weights, strength in contextual_grid():
        train_noise = contextual_noise(components, state.reliability, train_importance, weights)
        held_noise = contextual_noise(components, state.reliability, held_importance, weights)
        for random in (False, True) if name.startswith("full@") else (False,):
            nt, nh = train_noise, held_noise
            if random:
                nt = matched_random_noise(nt, train_importance, state.X)
                nh = matched_random_noise(nh, held_importance, held_x, SEED + 1)
            key = f'{name.replace("full@", "random@", 1) if random else name}:{strength}'
            train_x = state.X * attenuation(nt, strength)
            test_x = held_x * attenuation(nh, strength)
            model = fit_lr(train_x, state.y, seed=SEED)
            result[key] = p_right(model, test_x, state.prior)
            if probe_data is not None and probe_candidates is not None and key in probe_candidates:
                probe_data[key] = (train_x, test_x)
            if diagnostics is not None:
                active = held_x != 0
                changes = strength * nh * active
                diagnostics[key] = {
                    "present_features": float(active.sum()),
                    "attenuation_sum": float(changes.sum()),
                    "source_occurrences": float(len(held)),
                    "attenuated_sources": float(np.any(changes > 0, axis=1).sum()),
                    "fully_protected_sources": float(np.all(held_importance == 1, axis=1).sum()),
                }
    return result


def _source_folds(sources: list[Source]) -> list[tuple[list[Source], list[Source]]]:
    by_id = {s.pair.row_id: s for s in sources}
    if len(by_id) != len(sources) or any(s.pair.split != "train" for s in sources):
        raise ValueError("Require unique Train sources")
    pairs: list[Pair] = [s.pair for s in sources]
    folds = [([by_id[p.row_id] for p in fit], [by_id[p.row_id] for p in held])
             for fit, held in leave_pair_of_authors_out_folds(pairs)]
    if {s.pair.row_id for _, held in folds for s in held} != set(by_id):
        raise ValueError("Author-pair folds do not cover every source")
    return folds


def _family(name: str) -> str:
    return name.split("@", 1)[0].split(":", 1)[0]


def choose(inner: list[tuple[list[Source], list[Source]]],
           annotations: dict[str, dict[Facet, Evidence]]) -> dict[str, str]:
    """Choose within each family by pooled inner macro-F1, then Brier and smaller strength."""
    truth, predictions = [], defaultdict(list)
    for fit, held in inner:
        truth.extend(int(s.pair.label == "Right-wing") for s in held)
        for name, probabilities in split_predictions(fit, held, annotations).items():
            predictions[name].extend(probabilities)
    if not truth:
        raise ValueError("No valid inner folds")
    rows = {}
    for name, probabilities in predictions.items():
        metrics = classification_metrics(np.asarray(truth), np.asarray(probabilities))
        strength = float(name.rsplit(":", 1)[1]) if ":" in name else 0.0
        rows[name] = (round(metrics["macro_f1"], 12), -metrics["brier"], -strength)
    families = dict.fromkeys(_family(name) for name in rows if _family(name) != "random")
    selected = {family: max((name for name in rows if _family(name) == family), key=rows.get)
                for family in families}
    selected["random"] = selected["full"].replace("full@", "random@", 1)
    return selected


def author_probe(sources: list[Source], annotations: dict[str, dict[Facet, Evidence]]) -> dict:
    """Closed-set, two-fold author recovery; never an unseen-author generalization score."""
    authors = np.asarray([s.pair.author for s in sources])
    _, counts = np.unique(authors, return_counts=True)
    if len(counts) < 2 or np.any(counts < 2):
        return {"status": "unavailable", "reason": "At least two sources per author are required."}
    splitter = StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED)
    actual: list[str] = []
    predicted: dict[str, list[str]] = defaultdict(list)
    for fit_index, held_index in splitter.split(np.zeros(len(sources)), authors):
        fit = [sources[i] for i in fit_index]
        held = [sources[i] for i in held_index]
        try:
            inner = _source_folds(fit)
        except ValueError as exc:
            return {"status": "unavailable", "reason": f"Author-probe inner folds: {exc}"}
        selected = choose(inner, annotations)
        families = ("Original", "full", "random")
        probe_candidates = {selected[family] for family in families}
        probes: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        split_predictions(fit, held, annotations, probe_data=probes,
                          probe_candidates=probe_candidates, shared_author_probe=True)
        fit_authors = np.asarray([s.pair.author for s in fit])
        held_authors = np.asarray([s.pair.author for s in held])
        actual.extend(held_authors.tolist())
        for family in families:
            train_x, held_x = probes[selected[family]]
            _, guesses = _author_classifier(train_x, held_x, fit_authors, held_authors)
            predicted[family].extend(guesses.tolist())
    metrics = {
        family: {"accuracy": float(accuracy_score(actual, guesses)),
                 "macro_f1": float(f1_score(actual, guesses, average="macro", zero_division=0)),
                 "n": len(actual)}
        for family, guesses in predicted.items()
    }
    return {"status": "completed", "protocol": "two stratified closed-set author folds", "metrics": metrics}


def evaluate(sources: list[Source], annotations: dict[str, dict[Facet, Evidence]]) -> dict:
    """Nested author-held-out evaluation; return aggregate results, not source predictions."""
    pooled: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    labels: dict[str, int] = {}
    fold_auc: dict[str, list[float]] = defaultdict(list)
    selected_strengths: dict[str, list[float]] = defaultdict(list)
    selected_weights: dict[str, list[str]] = defaultdict(list)
    diagnostic_totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    mask_predictions: dict[str, dict[str, list[np.ndarray]]] = defaultdict(lambda: defaultdict(list))
    masks: dict[str, np.ndarray] = {}
    folds = _source_folds(sources)
    for fit, held in folds:
        selected = choose(_source_folds(fit), annotations)
        diagnostics: dict[str, dict[str, float]] = {}
        probes: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        probe_families = ("Original", "full", "random")
        probe_candidates = {selected[family] for family in probe_families}
        predictions = split_predictions(fit, held, annotations, diagnostics, probes, probe_candidates)
        y = np.asarray([int(s.pair.label == "Right-wing") for s in held])
        masks_fit = np.stack([s.mask for s in fit])
        for family in probe_families:
            train_x, test_x = probes[selected[family]]
            predicted_mask = _mask_predictions(train_x, test_x, masks_fit, masks_fit.shape[1])
            for source, prediction in zip(held, predicted_mask, strict=True):
                masks[source.pair.row_id] = source.mask
                mask_predictions[family][source.pair.row_id].append(prediction)
        for family, candidate in selected.items():
            probabilities = predictions[candidate]
            fold_auc[family].append(float(roc_auc_score(y, probabilities)))
            if ":" in candidate:
                selected_strengths[family].append(float(candidate.rsplit(":", 1)[1]))
            if "@" in candidate:
                selected_weights[family].append(candidate.split("@", 1)[1].split(":", 1)[0])
            if candidate in diagnostics:
                for key, value in diagnostics[candidate].items():
                    diagnostic_totals[family][key] += value
            for source, label, probability in zip(held, y, probabilities, strict=True):
                rid = source.pair.row_id
                labels[rid] = int(label)
                pooled[family][rid].append(float(probability))
    metrics = {}
    for family, values in pooled.items():
        ids = sorted(values)
        metrics[family] = classification_metrics(
            np.asarray([labels[rid] for rid in ids]),
            np.asarray([np.mean(values[rid]) for rid in ids]),
        )
        metrics[family]["mean_fold_auc"] = float(np.mean(fold_auc[family]))
        metrics[family]["folds"] = len(fold_auc[family])
        if family in selected_strengths:
            metrics[family]["selected_strength_counts"] = {
                str(value): selected_strengths[family].count(value) for value in STRENGTHS
            }
        if family in selected_weights:
            metrics[family]["selected_weight_counts"] = {
                name: selected_weights[family].count(name)
                for name in ("balanced", *COMPONENTS)
            }
        if family in diagnostic_totals:
            totals = diagnostic_totals[family]
            metrics[family]["mean_attenuation_per_present_feature"] = (
                totals["attenuation_sum"] / totals["present_features"]
                if totals["present_features"] else None
            )
            metrics[family]["attenuated_source_fold_fraction"] = (
                totals["attenuated_sources"] / totals["source_occurrences"]
            )
            metrics[family]["fully_protected_source_fold_fraction"] = (
                totals["fully_protected_sources"] / totals["source_occurrences"]
            )
    mask_recovery = {}
    for family, rows in mask_predictions.items():
        ids = sorted(rows)
        actual = np.stack([masks[rid] for rid in ids])
        predicted = np.stack([np.mean(rows[rid], axis=0) for rid in ids])
        aucs = [float(roc_auc_score(actual[:, j], predicted[:, j]))
                for j in range(actual.shape[1]) if len(np.unique(actual[:, j])) == 2]
        mask_recovery[family] = {
            "macro_field_auc": float(np.mean(aucs)) if aucs else None,
            "fields_with_auc": len(aucs),
            "interpretation": "source-averaged held-author predictions; association, not extractor bias",
        }
    return {"experiment_id": "EXP-CTX-TRAIN-001", "scope": "verified Train only",
            "outer_folds": len(folds), "metrics": metrics, "mask_recovery": mask_recovery,
            "closed_set_author_probe": author_probe(sources, annotations), "seed": SEED,
            "software": {"python": platform.python_version(), "numpy": np.__version__,
                         "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
            "limitations": [
                "Evidence annotations and their claimed independence are not verified by code.",
                "Feature weights affect classifier representations, not the original text.",
                "Author recovery is closed-set and not unseen-author generalization.",
                "Internal V1-V3 leave-one-author-out statistics share fit-set vocabulary and IDF.",
                "Nested classification selection does not validate narrative preservation.",
                "Random control uses the full method's selected weights and strength and matches per-document attenuation.",
            ]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if args.out.resolve().is_relative_to(root):
        raise ValueError("Output must be outside the repository")
    if args.out.exists():
        raise FileExistsError("Output already exists")
    sources = load_verified_sources(args.train, args.manifest)
    evidence = load_evidence(args.evidence, sources, digest(args.train))
    result = evaluate(sources, evidence)
    result["train_sha256"] = digest(args.train)
    result["evidence_review_type"] = json.loads(args.evidence.read_text(encoding="utf-8"))["review_type"]
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate result written to the requested private location.")


if __name__ == "__main__":
    main()
