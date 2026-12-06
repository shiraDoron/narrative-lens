"""Replay fixed legacy configurations on the same outer folds."""
import json
import sys
from dataclasses import asdict
from pathlib import Path

from run import ROOT, OuterRecord, binary, leave_pair_of_authors_out_folds, load_train_dev_pairs

LEGACY = ROOT / "artifacts/experiments/independent_evaluation/feature_noise_neutralization"
sys.path.insert(0, str(LEGACY))
import feature_noise_neutralization as v1
import feature_noise_v2 as v2


def legacy_rows(pairs):
    return [{"id": p.row_id, "author": p.author, "label": p.label,
             "text": {"Original": p.original, "FewShot": p.few_shot}} for p in pairs]


def main():
    derived, out = map(Path, sys.argv[1:])
    pairs, _ = load_train_dev_pairs(derived / "cohort_train_dev.csv", derived / "corpus_train_dev.jsonl")
    results = []
    for fold, (fit, held) in enumerate(leave_pair_of_authors_out_folds(p for p in pairs if p.split == "train")):
        tr, te = legacy_rows(fit), legacy_rows(held)
        s1, s2 = v1.fit_state(tr), v2.fit_state(tr)
        for strength in (0.1, 0.25, 0.5):
            variants = {
                f"legacy_v1_remove_{strength}": v1.predict("remove", s1, te, round(strength * s1.X.shape[1])),
                f"legacy_v2_remove_{strength}": v2.predict(s2, te, {"method": "hard_remove", "param": strength}),
            }
            for name, scores in variants.items():
                results.extend(OuterRecord(fold, name, p.row_id, p.author, int(y), float(score))
                               for p, y, score in zip(held, binary(held), scores, strict=True))
        print(f"Legacy fixed fold {fold + 1}", flush=True)
    out.write_text(json.dumps([asdict(r) for r in results]), encoding="utf-8")


if __name__ == "__main__":
    main()
