"""Record reproducible versions without copying private input contents to results."""
import argparse
import hashlib
import json
from pathlib import Path
import platform

import numpy
import scipy
import sklearn

from common import ROOT

BASE = "7c496e1f6d5d4da9f858c68ded71b9a7bf113930"
OUTPUT = ROOT / "results/structural_shortcut"
CODE = "experiments/structural_shortcut/"


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def text_digest(path):
    return hashlib.sha256(path.read_text(encoding="utf-8-sig").encode("utf-8")).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--derived", type=Path, required=True)
    cli.add_argument("--templates", type=Path, required=True)
    cli.add_argument("--experiment", action="append", default=[])
    a = cli.parse_args()
    template = [a.templates / k for k in ("corpus.jsonl", "corpus.manifest.json")]
    paired = [a.derived / k for k in ("cohort_train_dev.csv", "corpus_train_dev.jsonl")]
    predictions = ROOT / "local/template_structure/predictions.json"
    specs = [
        ("structural-mask-audit-v1", "audit.py", "audit.json", [*template, *paired, predictions],
         "96 Train; 9 authors; 24 LPAO; closed-set author probe with stratified 5-fold; C=1; threshold=.5; seed=7",
         "Provisional labels; author/label/topic confounding; overlapping folds; lexical overlapping topic buckets"),
        ("structural-preservation-v1", "audit.py", "audit.json", [*template, *paired, predictions],
         "14 harmed and 4 control cases read by Codex; regex cues for 96 Train; matched 96 Train/43 Dev export",
         "Single reviewer; cue flags miss semantics; no human certification"),
        ("structural-neutralization-v1", "probe.py", "neutralization.json",
         [*template, *paired, predictions, a.derived / "representations.jsonl"],
         "24 LPAO; C=1 balanced liblinear; word TF-IDF ngrams 1-2 min_df=2; lambda=.5/1; dropout=.25 x4; seed=7",
         "Small descriptive cohort; linear/RBF probes cannot bound all possible recovery methods"),
        ("structural-extractor-stability-v1", "extract.py", "extraction_primary.json", [*template, *paired],
         "Four Train texts for prompt/model comparisons; two separately selected screened paraphrases",
         "Small CPU pilot; Qwen family; rewrite screen was AI, not human; no demonstrations in historical prompt"),
    ]
    for eid, script, result, private, config, limits in specs:
        if a.experiment and eid not in a.experiment:
            continue
        output = OUTPUT / result
        if not output.exists():
            continue
        sources = [CODE + p for p in (script, "common.py", "manifest.py")]
        sources += ["src/neutralization/structural_shortcut.py", "src/neutralization/template_structure.py"]
        artifact_names = [result]
        if eid == "structural-extractor-stability-v1" and (OUTPUT / "extraction_alternate.json").exists():
            artifact_names.extend(("extraction_alternate.json", "EXTRACTOR_HE.md"))
            sources.append("src/neutralization/extraction_stability.py")
        if eid == "structural-preservation-v1":
            artifact_names.append("PRESERVATION_HE.md")
        d = {
            "experiment_id": eid, "date": "2026-12-07", "base_commit": BASE,
            "code": CODE + script, "code_sha256_utf8_lf": {p: text_digest(ROOT / p) for p in sources},
            "dataset": "historical sanitized matched Train/Dev handoff; analysis Train only",
            "data_sha256": {p.name: digest(p) for p in private},
            "configuration": config, "limits": limits,
            "metrics": {n: text_digest(OUTPUT / n) for n in artifact_names},
            "software": {"python": platform.python_version(), "numpy": numpy.__version__,
                         "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
        }
        (OUTPUT / (eid + ".manifest.json")).write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
