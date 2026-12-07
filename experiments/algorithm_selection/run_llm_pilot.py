"""Small prompt-level LLM portability pilot on one held-out Train fold."""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score

from neutralization.data.loader import leave_pair_of_authors_out_folds
from neutralization.semantic_decomposition.anchored_evidence import evidence_text
from neutralization.template_structure import FIELDS
try:
    from experiments.algorithm_selection.run_nested import load_sources
except ModuleNotFoundError:
    from run_nested import load_sources  # type: ignore[no-redef]

ARMS = ("Original", "Few-Shot", "Fixed Template Soft", "Evidence Only",
        "Field Values Only", "Content and Mask", "Combined Method")
SEED = 20261207
PROMPT_PATH = Path(__file__).parent / "prompts" / "llm_combined_pilot.txt"


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def request(port: int, route: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(f"http://127.0.0.1:{port}{route}", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as response:
        return json.load(response)


def mask_text(source) -> str:
    fields = [name for name, present in zip(FIELDS, source.mask, strict=True) if present]
    return "present=" + ",".join(fields) + "; absent=" + ",".join(
        name for name, present in zip(FIELDS, source.mask, strict=True) if not present)


def representation(source, arm: str) -> str:
    if arm == "Original":
        return "Original text:\n" + source.pair.original
    if arm == "Few-Shot":
        return "Few-Shot rewrite:\n" + source.pair.few_shot
    if arm == "Fixed Template Soft":
        return "Soft template:\n" + source.soft
    if arm == "Evidence Only":
        return "Anchored evidence (exact source excerpts):\n" + evidence_text(source.evidence)
    if arm == "Field Values Only":
        return "Extracted field values:\n" + source.values
    if arm == "Content and Mask":
        return ("Extracted field values:\n" + source.values + "\n\nField-presence mask:\n"
                + mask_text(source))
    if arm == "Combined Method":
        return ("Original text:\n" + source.pair.original + "\n\nAnchored evidence:\n"
                + evidence_text(source.evidence) + "\n\nExtracted field values:\n" + source.values
                + "\n\nSeparate extraction metadata (not evidence of narrative):\n"
                + mask_text(source))
    raise KeyError(arm)


def sample_fold(sources):
    pairs = [source.pair for source in sources]
    source_by_id = {source.pair.row_id: source for source in sources}
    for fold_idx, (fit_pairs, held_pairs) in enumerate(leave_pair_of_authors_out_folds(pairs)):
        if len(held_pairs) < 8:
            continue
        fit = [source_by_id[p.row_id] for p in fit_pairs]
        held = [source_by_id[p.row_id] for p in held_pairs]
        # Pick sources by a frozen identifier hash; no labels or model outputs enter selection.
        held = sorted(held, key=lambda s: hashlib.sha256(
            ("EXP-LLM-COMBINED-001:" + s.pair.row_id).encode()).hexdigest())[:8]
        return fold_idx, fit, held
    raise ValueError("No outer Train fold contains eight held-out sources")


def build_prompt(arm: str, demos, query: str) -> str:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    demo_text = "\n\n".join(
        f"Demonstration {i + 1}\nLabel: {demo.pair.label.upper().replace('-WING', '')}"
        f"\nOriginal text:\n{demo.pair.original}"
        for i, demo in enumerate(demos))
    filled = template.replace("{{DEMOS}}", demo_text).replace("{{ARM}}", arm).replace("{{QUERY}}", query)
    return ("<|im_start|>system\n" + filled.split("\n---USER---\n", 1)[0]
            + "<|im_end|>\n<|im_start|>user\n"
            + filled.split("\n---USER---\n", 1)[1]
            + "<|im_end|>\n<|im_start|>assistant\n")


def run(server: Path, model: Path, train: Path, manifest: Path,
        old_nested: Path, output: Path, local: Path) -> dict:
    if output.exists():
        raise FileExistsError(output)
    if not server.is_file() or not model.is_file():
        raise FileNotFoundError("Use existing local llama-server and GGUF paths")
    sources = load_sources(train, manifest)
    fold_idx, fit, held = sample_fold(sources)
    nested = json.loads(old_nested.read_text(encoding="utf-8"))
    selection = next(item for item in nested["fold_selections"] if item["fold"] == fold_idx)
    selected_combined = selection["chosen"]["Combined Method"]
    labels_seen = {"Left-wing": 0, "Right-wing": 0}
    for source in fit:
        labels_seen[source.pair.label] += 1
    demos = []
    for label in labels_seen:
        candidates = sorted((s for s in fit if s.pair.label == label),
                            key=lambda s: hashlib.sha256(("demo:" + s.pair.row_id).encode()).hexdigest())
        demos.append(candidates[0])

    local.mkdir(parents=True, exist_ok=True)
    prompts_path = local / "prompts.jsonl"
    predictions_path = local / "predictions.jsonl"
    if prompts_path.exists() or predictions_path.exists():
        raise FileExistsError("Local LLM pilot output already exists")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    records = []
    representation_hashes: dict[str, list[str]] = {arm: [] for arm in ARMS}
    with tempfile.TemporaryFile(mode="w+b") as log:
        process = subprocess.Popen(
            [str(server), "-m", str(model), "--host", "127.0.0.1", "--port", str(port),
             "-t", "4", "-c", "8192", "--no-webui"], stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 240
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f"Local model server exited with code {process.returncode}")
                try:
                    health = request(port, "/health")
                    if health.get("status") == "ok":
                        break
                except (urllib.error.URLError, TimeoutError):
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError("Local llama-server did not become ready")
                time.sleep(1)
            with prompts_path.open("x", encoding="utf-8") as prompt_file:
                with predictions_path.open("x", encoding="utf-8") as prediction_file:
                    for source in held:
                        for arm in ARMS:
                            query = representation(source, arm)
                            representation_hash = sha256_bytes(query.encode("utf-8"))
                            representation_hashes[arm].append(representation_hash)
                            prompt = build_prompt(arm, demos, query)
                            prompt_hash = sha256_bytes(prompt.encode("utf-8"))
                            prompt_file.write(json.dumps({"arm": arm, "row_id": source.pair.row_id,
                                                         "prompt_sha256": prompt_hash,
                                                         "representation_sha256": representation_hash,
                                                         "prompt": prompt}, ensure_ascii=False) + "\n")
                            response = request(port, "/completion", {
                                "prompt": prompt, "temperature": 0, "seed": SEED,
                                "n_predict": 8, "grammar": 'root ::= "LEFT" | "RIGHT"',
                                "stop": ["<|im_end|>"],
                            })
                            pred = response["content"].strip().upper()
                            if pred not in {"LEFT", "RIGHT"}:
                                raise ValueError(f"Unexpected constrained model output {pred!r}")
                            row = {"fold": fold_idx, "arm": arm, "row_id": source.pair.row_id,
                                   "y": source.pair.label.upper().replace("-WING", ""),
                                   "prediction": pred, "prompt_sha256": prompt_hash,
                                   "representation_sha256": representation_hash}
                            prediction_file.write(json.dumps(row) + "\n")
                            records.append(row)
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    arm_metrics = {}
    for arm in ARMS:
        arm_rows = [row for row in records if row["arm"] == arm]
        y_true = [row["y"] for row in arm_rows]
        y_pred = [row["prediction"] for row in arm_rows]
        arm_metrics[arm] = {"n": len(arm_rows), "accuracy": float(accuracy_score(y_true, y_pred)),
                            "macro_f1": float(f1_score(y_true, y_pred, labels=["LEFT", "RIGHT"],
                                                       average="macro", zero_division=0))}
    prompt_hashes = {arm: sorted({r["prompt_sha256"] for r in records if r["arm"] == arm})
                     for arm in ARMS}
    report = {
        "experiment_id": "EXP-LLM-COMBINED-001",
        "scope": "one deterministic outer fold from existing Train only; eight hash-selected sources; no Dev/Test",
        "model": {"family": "Qwen 2.5 0.5B Instruct Q8_0 (local GGUF)",
                  "model_sha256": sha256_file(model), "server_sha256": sha256_file(server)},
        "prompt_sha256": sha256_file(PROMPT_PATH),
        "runtime": {"server": "llama.cpp llama-server 0.7.0-dev build 11887 commit 6050b467c",
                    "threads": 4,
                    "context": 8192, "temperature": 0, "seed": SEED, "constrained_labels": True},
        "fold": fold_idx,
        "fit_demos": 2,
        "combined_nested_selection": selected_combined,
        "arms": arm_metrics,
        "distinct_query_hash_counts": {arm: len(hashes) for arm, hashes in prompt_hashes.items()},
        "distinct_representation_hash_counts": {arm: len(set(hashes))
                                                for arm, hashes in representation_hashes.items()},
        "mean_distinct_representations_per_source": float(np.mean([
            len({sha256_bytes(representation(source, arm).encode("utf-8")) for arm in ARMS})
            for source in held])),
        "unique_prompt_hashes_across_arms_per_source": float(np.mean([
            len({r["prompt_sha256"] for r in records if r["row_id"] == source.pair.row_id})
            for source in held])),
        "input_hashes": {arm: hashes for arm, hashes in prompt_hashes.items()},
        "local_prompts": "local/algorithm_selection/llm_combined_pilot/prompts.jsonl (private, ignored)",
        "local_predictions": "local/algorithm_selection/llm_combined_pilot/predictions.jsonl (private, ignored)",
        "interpretation_limits": [
            "Prompt-level portability pilot, not the same feature-weighting operation used by the linear classifier.",
            "Eight sources from one author-held-out fold cannot establish a stable ranking.",
            "The 0.5B quantized local model is a low-capacity proxy; no paid service or external API was used.",
            "Anchored excerpts are lexical source spans, not validated semantic claims.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("server", "model", "train", "manifest", "old-nested", "output", "local"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    report = run(args.server, args.model, args.train, args.manifest, args.old_nested,
                 args.output, args.local)
    print(json.dumps({"experiment_id": report["experiment_id"], "arms": report["arms"],
                      "distinct_representation_hash_counts": report["distinct_representation_hash_counts"]}, indent=2))


if __name__ == "__main__":
    main()
