"""Build local, method-blinded Train preservation packets for two reviewers.

Reads only the verified 96-row Train export. Source text, reviewer packets, and
the pair-to-method key are written under ignored ``local/`` and must not be
distributed until source-level rights clearance is documented.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
TRAIN_PATH = ROOT / "local/recovered/20261208/converted/train_only.csv"
DEFAULT_OUTPUT = ROOT / "local/narrative_preservation_review_20261215"
CONDITIONS = ("few_shot", "soft", "ultra", "evidence_only")
PER_CONDITION = 6
SEED = 20261215


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _extract_evidence(text: str) -> str:
    # Import the project's frozen extractive candidate function; it returns
    # exact original sentences and never generates wording.
    from neutralization.semantic_decomposition.anchored_evidence import evidence_text, extract_anchored_evidence

    representation = extract_anchored_evidence(text)
    return evidence_text(representation) if representation.get("anchors") else ""


def _candidate_rows(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    candidates = {condition: [] for condition in CONDITIONS}
    for row in rows:
        original = row["original"].strip()
        if not original:
            continue
        values = {
            "few_shot": row["few_shot"].strip(),
            "soft": row["soft"].strip(),
            "ultra": row["ultra"].strip(),
            "evidence_only": _extract_evidence(original).strip(),
        }
        for condition, transformed in values.items():
            if transformed and transformed != original:
                candidates[condition].append(
                    {"pair_id": row["pair_id"], "original": original, "transformed": transformed}
                )
    return candidates


def select_disjoint_pairs(
    candidates: dict[str, list[dict[str, str]]], *, seed: int = SEED
) -> list[dict[str, str]]:
    """Select six per condition by deterministic hash rank, with no source reuse."""
    available = set(candidates)
    selected: list[dict[str, str]] = []
    used_sources: set[str] = set()
    # Condition order is fixed before reading text or calculating extraction.
    for condition in CONDITIONS:
        ordered = sorted(
            candidates[condition],
            key=lambda item: hashlib.sha256(f"{seed}:{condition}:{item['pair_id']}".encode()).hexdigest(),
        )
        chosen = [item for item in ordered if item["pair_id"] not in used_sources][:PER_CONDITION]
        if len(chosen) != PER_CONDITION:
            raise ValueError(f"Insufficient eligible Train sources for {condition}: {len(chosen)} of {PER_CONDITION}")
        for item in chosen:
            used_sources.add(item["pair_id"])
            selected.append({**item, "condition": condition})
    if len(available) != len(CONDITIONS):
        raise AssertionError("Condition inventory changed unexpectedly")
    return selected


def reviewer_rows(selected: list[dict[str, str]], reviewer: str) -> list[dict[str, str]]:
    rng = random.Random(SEED + (0 if reviewer == "A" else 7919))
    items = list(selected)
    rng.shuffle(items)
    output = []
    for index, item in enumerate(items, start=1):
        swap = bool(rng.getrandbits(1))
        first, second = (item["transformed"], item["original"]) if swap else (item["original"], item["transformed"])
        output.append({
            "pair_id": f"R{index:03d}", "text_a": first, "text_b": second,
            "source_pair_id": item["pair_id"], "condition": item["condition"],
            "original_side": "B" if swap else "A",
        })
    return output


def _write_workbook(path: Path, rows: list[dict[str, str]]) -> None:
    workbook = Workbook()
    instructions = workbook.active
    instructions.title = "Instructions"
    instructions.append(["Blind narrative preservation review"])
    instructions.append(["Each pair contains one source and one transformed version; their order is randomized. Compare only the texts."])
    instructions.append(["Do not infer author identity or guess the transformation method. Judge only the texts and the rubric."])
    instructions.append(["For each dimension mark same / different / unclear / not applicable. 'Same' means no material difference; use 'unclear' when context is insufficient."])
    instructions.append(["Signal means source-grounded narrative claims/evidence, including stance, values, responsibility, legitimacy, state role, and causal support."])
    instructions.append(["Carrier means wording/relations needed to preserve who did or said what, polarity, certainty, force, quantities, responsibility, and causal direction."])
    instructions.append(["Cite short spans or explain briefly. A missing span is not automatically Noise; do not infer beyond the pair."])
    instructions.append(["A blank or unclear judgment is not evidence of preservation. Do not use classifier predictions."])
    sheet = workbook.create_sheet("Review")
    fields = [
        "Pair ID", "Text A", "Text B", "Facts / numbers", "Attribution / quote scope",
        "Negation", "Modality / certainty", "Claim force", "Responsibility",
        "Causality", "Stance / values", "Legitimacy / state role",
        "Narrative evidence coverage", "Carrier preserved?", "Material omission or addition",
        "Overall meaning equivalent?", "Evidence / rationale",
    ]
    sheet.append(fields)
    for item in rows:
        sheet.append([item["pair_id"], item["text_a"], item["text_b"], *([""] * (len(fields) - 3))])
    header_fill = PatternFill("solid", fgColor="233B50")
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    widths = [12, 72, 72, 22, 25, 16, 23, 17, 20, 20, 22, 24, 26, 22, 30, 22, 48]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "D2"
    sheet.auto_filter.ref = sheet.dimensions
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.row_dimensions[row[0].row].height = 110
    instructions.column_dimensions["A"].width = 120
    for row in instructions.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    workbook.save(path)


def build(train_path: Path = TRAIN_PATH, output_dir: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    local_root = (ROOT / "local").resolve()
    if local_root not in output_dir.parents:
        raise ValueError("Output directory must be inside repository local/")
    if train_path.resolve() != TRAIN_PATH.resolve():
        raise ValueError("Only the verified frozen Train export is allowed")
    with train_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"pair_id", "original", "few_shot", "soft", "ultra"}
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError("Train CSV is missing required fields")
        rows = list(reader)
    if len(rows) != 96 or len({row["pair_id"] for row in rows}) != 96:
        raise ValueError("Expected exactly 96 uniquely keyed frozen Train sources")
    selected = select_disjoint_pairs(_candidate_rows(rows))
    output_dir.mkdir(parents=True, exist_ok=True)
    for reviewer in ("A", "B"):
        _write_workbook(output_dir / f"reviewer_{reviewer}_blind.xlsx", reviewer_rows(selected, reviewer))
    key = {
        reviewer: [
            {"reviewer_pair_id": row["pair_id"], "source_pair_id": row["source_pair_id"],
             "condition": row["condition"], "original_side": row["original_side"]}
            for row in reviewer_rows(selected, reviewer)
        ]
        for reviewer in ("A", "B")
    }
    (output_dir / "private_pair_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "scope": "frozen Train only",
        "train_rows": len(rows),
        "review_pairs": len(selected),
        "per_condition": PER_CONDITION,
        "conditions_in_private_key_only": list(CONDITIONS),
        "source_reuse_across_conditions": False,
        "reviewer_packets": "same comparisons, independently shuffled and oriented",
        "selection_seed": SEED,
        "train_sha256": _sha256(train_path),
        "builder_sha256": _sha256(Path(__file__).resolve()),
        "reviewer_packet_sha256": {
            reviewer: _sha256(output_dir / f"reviewer_{reviewer}_blind.xlsx")
            for reviewer in ("A", "B")
        },
        "rights": "unverified per source; local preparation only; do not distribute",
        "human_review_status": "not yet reviewed",
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(build(output_dir=args.output), ensure_ascii=False, indent=2))
