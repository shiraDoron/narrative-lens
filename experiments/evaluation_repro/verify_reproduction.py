"""Verify full nested refits against independent evaluation checkpoints."""
import json
from pathlib import Path

from run import ROOT


def probability_index(payload: dict) -> dict:
    records = payload["records"]
    index = {(r["method"], r["fold"], r["row_id"], r["author"], r["y"]): r["p_right"] for r in records}
    if len(index) != len(records):
        raise ValueError("Duplicate prediction keys in the V3 checkpoint")
    return index


def main() -> None:
    local = ROOT / "local/evaluation"
    fresh = json.loads((local / "v3.json").read_text(encoding="utf-8"))
    archive = json.loads((local / "v3_archived_replay.json").read_text(encoding="utf-8"))
    fresh_choices = {x["fold"]: x["chosen"] for x in fresh["choices"]}
    archive_choices = {x["fold"]: x["chosen"] for x in archive["choices"]}
    if fresh_choices != archive_choices:
        raise ValueError("Independent V3 selection did not match the archived choices")
    new_p, old_p = probability_index(fresh), probability_index(archive)
    if new_p.keys() != old_p.keys():
        raise ValueError("V3 reruns have different prediction coverage")
    distance = max(abs(new_p[k] - old_p[k]) for k in new_p)
    if distance != 0:
        raise ValueError(f"V3 checkpoints differ by up to {distance}")

    legacy = json.loads((local / "legacy_nested.json").read_text(encoding="utf-8"))
    fast_legacy = json.loads((local / "legacy_nested_fast.json").read_text(encoding="utf-8"))
    if legacy != fast_legacy:
        raise ValueError("Optimized and original legacy nested predictions differ")

    path = ROOT / "results/evaluation_repro/lpao.json"
    summary = json.loads(path.read_text(encoding="utf-8"))
    proof = {
        "v3_computed_inner_folds": sum(x["inner_folds"] for x in fresh["choices"]),
        "v3_outer_fold_choices_matched": len(fresh_choices),
        "v3_exact_held_out_predictions_matched": len(new_p),
        "legacy_exact_nested_predictions_matched": len(legacy),
        "max_probability_difference": distance,
    }
    summary["v3_checkpoint_mode"] = "archived_replay_and_independent_nested_refit_exact_forecasts"
    summary["reproduction_verification"] = proof
    path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(proof))


if __name__ == "__main__":
    main()
