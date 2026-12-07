"""Build private workbook matrices and aggregate the qualitative AI review."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import secrets

from fixed_template_review import AXES, FIELDS, load, sample, sentence_spans

STATUS = {"S": "supported", "P": "partly_supported", "X": "unsupported_or_wrong_role", "U": "unclear"}
AXIS = {"Y": "Changed", "N": "No change noted", "U": "Unclear"}


def run(a):
    rows = load(a.train, a.dev, a.cohort, a.corpus)
    review = json.loads((a.private / "fixed_rendering_review.json").read_text(encoding="utf-8"))
    qualitative_path = a.private / "fixed_codex_decisions.json"
    annotations = json.loads(qualitative_path.read_text(encoding="utf-8-sig"))
    annotated = dict(zip(sample(rows, 4), annotations, strict=True))
    key_path = a.private / "fixed_template_review_key.json"
    if key_path.exists():
        key = json.loads(key_path.read_text(encoding="utf-8"))
        if set(key) != set(rows) or len(set(key.values())) != len(rows):
            raise ValueError("Fixed Template key differs from the verified exports")
    else:
        key = {rid: "FT-" + secrets.token_hex(6).upper() for rid in rows}
        key_path.write_text(json.dumps(key, indent=2), encoding="utf-8")
    pair_headers = ["Blind Pair ID", "Original", "Fixed Template Rewrite", "Stance", "Values", "Attribution",
                    "Responsibility", "Causality", "Strength", "Time", "Hedging", "Legitimacy", "Overall",
                    "Confidence", "Notes", "Split", "Rendering", "AI review status", *[x.replace("_", " ").title()
                    for x in AXES], "Omitted digit cues", "AI review note"]
    evidence_headers = ["Blind source ID", "Split", "Field", "Field value", "Literal check", "Codex support",
                        "Source offsets", "Exact source context", "Qwen pilot status", "Qwen source offsets"]
    pairs, evidence = [pair_headers], [evidence_headers]
    panel = {}
    for rid in sorted(rows, key=lambda k: key[k]):
        row, label = rows[rid], annotated.get(rid)
        checks = review["checks"][rid]
        split = "Train" if row["split"] == "train" else "Dev"
        stats = panel.setdefault(split, {"axes_by_variant": {v: {a: Counter() for a in AXES}
                                 for v in ("soft", "ultra")}, "fields": {f: Counter() for f in FIELDS},
                                 "reviewed_sources": 0, "qwen_codex_axis_agreement": Counter()})
        stats["reviewed_sources"] += label is not None
        codes = label["axes"].replace(" ", "") if label else " " * len(AXES)
        if len(codes) != len(AXES):
            raise ValueError("Incomplete review axes")
        qwen = review["ai"].get(rid, {})
        for arm in ("soft", "ultra"):
            if label:
                for axis, code in zip(AXES, codes, strict=True):
                    stats["axes_by_variant"][arm][axis][AXIS[code]] += 1
                    if arm in qwen:
                        stats["qwen_codex_axis_agreement"].update(compared=1, matched=qwen[arm][axis] == code)
            pairs.append([key[rid] + "-" + arm.upper(), row["original"], row[arm], *([None] * 12),
                          split, arm.title(), "Codex AI reviewed" if label else "Automated cues only",
                          *[AXIS.get(code) for code in codes], ", ".join(checks["numbers"][arm]) or None,
                          label["note"] if label else None])
        filled = [f for f in FIELDS if row["fields"][f]]
        field_labels = dict(zip(filled, label["support"].split(), strict=True)) if label else {}
        units = sentence_spans(row["original"])
        for f in FIELDS:
            check = checks["fields"][f]
            qf = qwen.get("fields", {}).get(f, {})
            raw = field_labels.get(f)
            status = STATUS[raw[0]] if raw else ("empty" if not row["fields"][f] else "pending")
            if label:
                stats["fields"][f][status] += 1
            if raw and len(raw) > 1:
                spans = [units[int(i)-1] for i in raw[1:].split(",")]
            else:
                spans = [check["span"]] if check["span"] else []
            offsets = ", ".join(f"{lo}:{hi}" for lo, hi in spans) or None
            context = "\n".join(row["original"][lo:hi] for lo, hi in spans) or None
            q_offsets = ":".join(map(str, qf["span"])) if qf.get("span") else None
            evidence.append([key[rid], split, f, row["fields"][f], check["status"], status,
                             offsets, context, qf.get("status"), q_offsets])
    (a.private / "fixed_workbook_matrix.json").write_text(json.dumps({"pairs": pairs, "evidence": evidence},
                                                                    ensure_ascii=False), encoding="utf-8")
    port = {"experiment_id": "EXP-FIXED-CODEX-003", "reviewer": "Codex, AI",
            "config": {"sample_id": "EXP-FIXED-PAIR-002", "sources_per_split": 4, "axes": AXES},
            "decisions_sha256": hashlib.sha256(qualitative_path.read_bytes()).hexdigest(),
            "workbook": {"sources": len(rows), "pair_rows": len(pairs)-1, "field_rows": len(evidence)-1},
            "results": panel,
            "limits": "One qualitative AI reviewer, same-source and paired renderings. Remaining rows contain automated cues only."}
    a.out.write_text(json.dumps(port, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "dev", "cohort", "corpus", "private", "out"):
        cli.add_argument("--" + name, required=True, type=Path)
    run(cli.parse_args())
