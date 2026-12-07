"""Paired local Qwen extraction interventions, restricted to Train."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen
from urllib.error import URLError

from common import ROOT, inputs, private_dir, topic_digest
from neutralization.template_structure import FIELDS
from neutralization.extraction_stability import normalize, settings


def request(url, data=None, timeout=8):
    req = Request(url, None if data is None else json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urlopen(req, timeout=timeout) as r:
        return json.load(r)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--derived", type=Path, required=True)
    p.add_argument("--templates", type=Path, required=True)
    p.add_argument("--server", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--limit", type=int, default=4)
    p.add_argument("--rewrite-dir", type=Path)
    p.add_argument("--alternate", action="store_true")
    p.add_argument("--port", type=int, default=18119)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--threads", type=int, default=6)
    a = p.parse_args()
    train, _, rows = inputs(a.derived, a.templates)
    metadata = json.loads((a.templates / "corpus.manifest.json").read_text(encoding="utf-8"))
    with a.weights.open("rb") as f:
        weight_sha = hashlib.file_digest(f, "sha256").hexdigest()
        expected = ("ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e"
                    if a.alternate else metadata["weight_sha256"])
        if weight_sha != expected:
            raise ValueError("Unexpected GGUF")
    variants = settings(metadata)
    sample = []
    for author in sorted({p.author for p in train}):
        sample.extend(sorted((p for p in train if p.author == author), key=lambda p: topic_digest(p.row_id))[:2])
    sample = sample[:a.limit]
    variants_for_run = {"baseline": variants["baseline"]} if a.alternate else variants.copy()
    jobs = [(p, key, p.few_shot if key == "few_shot_input" else p.original)
            for p in sample for key in variants_for_run]
    rewrite_inputs = {}
    rewrite_checksums = {}
    rewrite_provenance = None
    if a.rewrite_dir and not a.alternate:
        review = a.rewrite_dir / "external_llm_review_20261101/external_llm_review_joined.csv"
        rewrites = a.rewrite_dir / "generated_rewrites.jsonl"
        with review.open(encoding="utf-8-sig", newline="") as handle:
            approved = {r["ID"] for r in csv.DictReader(handle)
                        if r["split"].casefold() == "train" and r["external_paraphrase_meaning_preserved"] == "Yes"}
        originals = {p.row_id: p for p in train if p.row_id in approved}
        rewrite_engines = {}
        with rewrites.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                rid = row["row_id"]
                if (rid in originals and row["condition"] == "Paraphrase" and not row["truncated"]
                        and row["original"] == originals[rid].original):
                    rewrite_inputs[rid] = row["rewrite"]
                    rewrite_engines[rid] = row.get("engine", "unrecorded in rewrite row")
        selected = sorted(rewrite_inputs, key=topic_digest)[:2]
        variants_for_run["screened_paraphrase"] = variants["baseline"]
        for rid in selected:
            p = originals[rid]
            if p not in sample:
                jobs.append((p, "baseline", p.original))
            jobs.append((p, "screened_paraphrase", rewrite_inputs[rid]))
        rewrite_checksums = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (review, rewrites)}
        generator = a.rewrite_dir / "generator_manifest.json"
        prompts = a.rewrite_dir / "rewrite_prompts.json"
        if generator.exists() and prompts.exists():
            metadata_rewrite = json.loads(generator.read_text(encoding="utf-8-sig"))
            rewrite_provenance = {k: metadata_rewrite[k] for k in ("repo", "revision", "sha256", "seed")}
            rewrite_provenance["scope"] = "archive-level metadata; individual rows may lack engine"
            for path in (generator, prompts):
                rewrite_checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    private = private_dir()
    url = f"http://127.0.0.1:{a.port}"
    suffix = "alternate" if a.alternate else "primary"
    with (private/f"extract_server_{suffix}.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen([str(a.server), "-m", str(a.weights), "--host", "127.0.0.1",
                                 "--port", str(a.port), "-t", str(a.threads), "-np", str(a.workers), "-c", "4096", "--no-webui"],
                                stdout=log, stderr=log,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            for _ in range(90):
                if proc.poll() is not None:
                    raise RuntimeError("Local llama.cpp exited; see ignored extract_server.log")
                try:
                    if request(url+"/health", timeout=1)["status"] == "ok":
                        break
                except (URLError, TimeoutError):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("llama.cpp timed out")

            def run(job):
                p, key, text = job
                system, grammar, aliases = variants_for_run[key]
                prompt = f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n"
                ck = topic_digest(key + str(p.row_id) + prompt + grammar + weight_sha)
                path = private / ("extract_" + ck + ".json")
                if path.exists():
                    return p.row_id, key, json.loads(path.read_text(encoding="utf-8"))
                response = request(url+"/completion", {"prompt": prompt, "grammar": grammar, "temperature": 0,
                                   "seed": 20261130, "n_predict": 384, "stop": ["<|im_end|>"]}, 400)
                try:
                    d = {"mask": normalize(response["content"], text, aliases)}
                except (ValueError, TypeError, AttributeError) as exc:
                    d = {"error": type(exc).__name__, "stopped_limit": bool(response.get("stopped_limit"))}
                temp = path.with_suffix(".tmp")
                temp.write_text(json.dumps(d), encoding="utf-8")
                temp.replace(path)
                return p.row_id, key, d

            masks = {p.row_id: {"archived": {"mask": {f: bool(rows[p.row_id]["fields"][f]) for f in FIELDS}}}
                     for p in {job[0] for job in jobs}}
            for p in {job[0] for job in jobs}:
                try:
                    masks[p.row_id]["archived_raw_reparsed"] = {
                        "mask": normalize(rows[p.row_id]["raw"], p.original, {})}
                except (ValueError, TypeError, AttributeError) as exc:
                    masks[p.row_id]["archived_raw_reparsed"] = {"error": type(exc).__name__}
            with ThreadPoolExecutor(max_workers=a.workers) as pool:
                for i, (rid, key, result) in enumerate(pool.map(run, jobs), 1):
                    masks[rid][key] = result
                    print(f"{i}/{len(jobs)}", flush=True)
        finally:
            proc.terminate()
            proc.wait(timeout=20)
    out = {"experiment_id": "structural-extractor-stability-v1", "n_sources": len(sample),
           "extractor": ({"repo": "Qwen/Qwen2.5-0.5B-Instruct-GGUF", "revision": "9217f5db79a29953eb74d5343926648285ec7e67",
                          "filename": a.weights.name, "weight_sha256": weight_sha} if a.alternate else
                         {k: metadata[k] for k in ("repo","revision","filename","weight_sha256")}),
           "operator": "Codex, local llama.cpp HTTP completion",
           "rewrite_archive_sha256": rewrite_checksums,
           "rewrite_archive_generator": rewrite_provenance,
           "normalization": "schema keys, null/blank/placeholders and copied full-sentence filter",
           "cache_note": ("Published 3B batch reused prompt completions from an initial 6-thread, 4-slot run "
                          "and completed the remaining jobs on 4 threads, 2 slots using the same executable."
                          if not a.alternate else "0.5B completions used 2 threads and 2 slots."),
           "no_extraction_demonstrations_reason": "Historical extraction prompt is zero-shot.",
           "rewrite_engine": sorted({str(rewrite_engines[i]) for i in selected}) if rewrite_checksums else [],
           "prompt_wrapper": "<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n",
           "extraction_demonstrations": 0, "requested_jobs": len(jobs),
           "invalid_by_arm": {key: sum("error" in r.get(key, {}) for r in masks.values()) for key in variants_for_run},
           "runtime_sha256": hashlib.sha256(a.server.read_bytes()).hexdigest(),
           "seed": 20261130, "temperature": 0, "max_tokens": 384, "workers": a.workers, "threads": a.threads,
           "variants": {k: {"system": v[0], "grammar": v[1], "aliases": v[2]} for k,v in variants_for_run.items()},
           "comparisons": {}}
    pairs = [("archived", "baseline")] if a.alternate else [
        ("archived", "baseline"), *(("baseline", name) for name in variants_for_run if name != "baseline")]
    pairs += [("archived", "archived_raw_reparsed"), ("archived_raw_reparsed", "baseline")]
    if a.alternate:
        primary = private / "masks_primary.json"
        if primary.exists():
            for rid, row in json.loads(primary.read_text(encoding="utf-8")).items():
                if rid in masks and "baseline" in row:
                    masks[rid]["primary_baseline"] = row["baseline"]
            pairs.append(("primary_baseline", "baseline"))
    for left, right in pairs:
        usable = [(r[left]["mask"], r[right]["mask"]) for r in masks.values()
                  if "mask" in r.get(left, {}) and "mask" in r.get(right, {})]

        out["comparisons"][f"{left}__{right}"] = {
            "valid_pairs": len(usable), "exact_mask_agreement": sum(a==b for a,b in usable),
            "per_field_changes": {f: sum(a[f]!=b[f] for a,b in usable) for f in FIELDS}}
    (ROOT/"results/structural_shortcut").mkdir(parents=True, exist_ok=True)
    (private/f"masks_{suffix}.json").write_text(json.dumps(masks), encoding="utf-8")
    (ROOT/f"results/structural_shortcut/extraction_{suffix}.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
