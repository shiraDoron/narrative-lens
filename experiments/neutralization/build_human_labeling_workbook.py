"""Build the local human-labelling workbook and its separate answer key.

Outputs (both written under the given output directory, which must stay git-ignored):
- human_labeling_workbook.xlsx: the annotator-facing file. Contains only blind IDs, texts,
  dropdowns and empty answer columns. No author, label, prediction, mask or prior annotation.
- key.json: maps every blind ID back to its source record. Never given to an annotator.
- build_manifest.json: counts, overlap statistics and source hashes (no texts).

Sheets:
1. Narrative_Labels: external texts, exact duplicates removed.
2. Preservation_OrigFewShot: Train/Dev Original vs Few-Shot pairs from the Test-free loader.
3. Evidence_Marking: the 30 semantic-audit texts (text only, no mask or AI annotation).
4. Preservation_FixedTemplate: placeholder only. No Test-free Fixed Template export was found.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import load_train_dev_pairs  # noqa: E402

PAIR_SAMPLE_SEED = "human-labeling-pairs-v1"
PAIR_SAMPLE_SIZE = 40
NARRATIVE_OPTIONS = ["Left-wing", "Right-wing", "Ambiguous", "Insufficient Evidence"]
PRESERVATION_OPTIONS = ["Preserved", "Partially Preserved", "Not Preserved"]
DIMENSIONS = [
    "Stance",
    "Values",
    "Attribution",
    "Responsibility",
    "Causality",
    "Strength",
    "Time",
    "Hedging",
    "Legitimacy",
]
EVIDENCE_ROLES = ["Narrative evidence", "Stylistic", "Topical", "Ambiguous"]
CONFIDENCE = ["High", "Medium", "Low"]
HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
HEADER_FONT = Font(bold=True)


def normalise(text: str) -> str:
    return " ".join(text.split())


def text_hash(text: str) -> str:
    return hashlib.sha256(normalise(text).encode("utf-8")).hexdigest()


def new_blind_id(prefix: str, used: set[str]) -> str:
    while True:
        candidate = f"{prefix}-{secrets.token_hex(3).upper()}"
        if candidate not in used:
            used.add(candidate)
            return candidate


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def style_sheet(ws, headers: list[str], widths: list[int]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width
    ws.freeze_panes = "B2"


def add_list_validation(ws, options: list[str], column: int, rows: int) -> None:
    dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True)
    dv.error = "Choose a value from the list."
    dv.errorTitle = "Invalid value"
    ws.add_data_validation(dv)
    letter = ws.cell(row=1, column=column).column_letter
    dv.add(f"{letter}2:{letter}{rows}")


def dedupe_external(external100: list[dict], blind_batch: list[dict]) -> tuple[list[dict], dict]:
    """Keep the first occurrence of each normalised text. Report overlap between sources."""
    seen: dict[str, str] = {}
    kept: list[dict] = []
    stats = {"external100": len(external100), "blind_batch": len(blind_batch), "exact_duplicates_removed": 0}
    sources = [("external100", external100, "id"), ("blind_batch", blind_batch, "review_id")]
    for source_name, records, id_key in sources:
        for record in records:
            digest = text_hash(record["text"])
            if digest in seen:
                stats["exact_duplicates_removed"] += 1
                stats.setdefault("overlap_sources", {})
                pair = f"{seen[digest]}<->{source_name}"
                stats["overlap_sources"][pair] = stats["overlap_sources"].get(pair, 0) + 1
                continue
            seen[digest] = source_name
            kept.append({"source": source_name, "source_id": str(record[id_key]), "text": record["text"]})
    stats["unique_texts"] = len(kept)
    return kept, stats


def build(args: argparse.Namespace) -> None:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    used_ids: set[str] = set()
    key: dict[str, dict] = {"narrative": [], "pairs": [], "evidence": [], "fixed_template": []}

    # Sheet 1: narrative labels for external texts
    external100 = read_jsonl(Path(args.external100))
    blind_batch = read_jsonl(Path(args.blind_batch))
    unique, dedupe_stats = dedupe_external(external100, blind_batch)
    random.SystemRandom().shuffle(unique)

    wb = Workbook()
    readme = wb.active
    readme.title = "Instructions"
    ws1 = wb.create_sheet("Narrative_Labels")
    cols1 = [
        "Blind ID", "Text", "Core Values", "Role of State", "Responsibility", "Legitimacy",
        "Author Stance", "Evidence", "Narrative Label", "Confidence", "Notes",
    ]
    style_sheet(ws1, cols1, [14, 70, 22, 22, 22, 18, 22, 40, 22, 14, 30])
    for record in unique:
        blind = new_blind_id("NL", used_ids)
        ws1.append([blind, record["text"]] + [""] * (len(cols1) - 2))
        for cell in ws1[ws1.max_row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        key["narrative"].append({"blind_id": blind, "source": record["source"], "source_id": record["source_id"]})
    last1 = ws1.max_row
    add_list_validation(ws1, NARRATIVE_OPTIONS, cols1.index("Narrative Label") + 1, last1)
    add_list_validation(ws1, CONFIDENCE, cols1.index("Confidence") + 1, last1)

    # Sheet 2: Original vs Few-Shot preservation (Train/Dev only, Test-free loader)
    pairs, load_audit = load_train_dev_pairs(Path(args.cohort), Path(args.corpus))
    ordered = sorted(pairs, key=lambda p: hashlib.sha256(f"{PAIR_SAMPLE_SEED}|{p.row_id}".encode()).hexdigest())
    chosen = ordered[:PAIR_SAMPLE_SIZE]
    ws2 = wb.create_sheet("Preservation_OrigFewShot")
    cols2 = ["Blind Pair ID", "Original", "Few-Shot Rewrite"] + [f"{d}" for d in DIMENSIONS] + ["Overall", "Confidence", "Notes"]
    style_sheet(ws2, cols2, [14, 60, 60] + [18] * len(DIMENSIONS) + [18, 14, 30])
    for pair in chosen:
        blind = new_blind_id("PP", used_ids)
        ws2.append([blind, pair.original, pair.few_shot] + [""] * (len(cols2) - 3))
        for cell in ws2[ws2.max_row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        key["pairs"].append({"blind_id": blind, "row_id": pair.row_id, "author": pair.author, "label": pair.label, "split": pair.split})
    last2 = ws2.max_row
    for offset in range(len(DIMENSIONS) + 1):
        add_list_validation(ws2, PRESERVATION_OPTIONS, 4 + offset, last2)
    add_list_validation(ws2, CONFIDENCE, cols2.index("Confidence") + 1, last2)

    # Sheet 3: evidence marking for the 30 semantic-audit texts (text only)
    audit_texts = read_jsonl(Path(args.audit_texts))
    ws3 = wb.create_sheet("Evidence_Marking")
    cols3 = ["Blind ID", "Text", "Evidence Span (exact quote)", "Role", "Confidence", "Notes"]
    style_sheet(ws3, cols3, [14, 70, 40, 22, 14, 30])
    for record in audit_texts:
        blind = new_blind_id("EV", used_ids)
        ws3.append([blind, record["text"], "", "", "", ""])
        for cell in ws3[ws3.max_row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        key["evidence"].append({"blind_id": blind, "source_blind_id": record.get("blind_id", "")})
    last3 = ws3.max_row
    add_list_validation(ws3, EVIDENCE_ROLES, cols3.index("Role") + 1, last3)
    add_list_validation(ws3, CONFIDENCE, cols3.index("Confidence") + 1, last3)

    # Sheet 4: Fixed Template preservation. No Test-free export exists, so no rows are added.
    ws4 = wb.create_sheet("Preservation_FixedTemplate")
    cols4 = ["Blind Pair ID", "Original", "Fixed Template Rewrite"] + DIMENSIONS + ["Overall", "Confidence", "Notes"]
    style_sheet(ws4, cols4, [14, 60, 60] + [18] * len(DIMENSIONS) + [18, 14, 30])
    ws4.append(["NO ROWS: a Test-free Train/Dev Fixed Template export has not been created yet."])
    ws4["A2"].font = Font(bold=True, color="C00000")

    # Instructions sheet
    instructions = [
        "הוראות תיוג אנושי - ביקורת נרטיב וראיות",
        "אין לנסות לנחש את המחבר, את תחזית המסווג או את שיטת השכתוב.",
        "",
        "גיליון Narrative_Labels: קראו את הטקסט וסמנו תווית נרטיב (Left-wing / Right-wing / Ambiguous / Insufficient Evidence).",
        "מלאו ערכים, אחריות וחוקיות לפי הטקסט בלבד. Insufficient Evidence = אין בטקסט ראיה מספקת לשיוך.",
        "",
        "גיליון Preservation_OrigFewShot: השוו Original ל-Few-Shot Rewrite בכל ממד.",
        "Preserved = הממד נשמר במלואו. Partially Preserved = נשמר חלקית או בעוצמה מופחתת. Not Preserved = שונה או הושמט.",
        "",
        "גיליון Evidence_Marking: העתיקו ציטוט מדויק (span) מהטקסט והגדירו את תפקידו: Narrative evidence / Stylistic / Topical / Ambiguous.",
        "אם יש כמה ראיות, הוסיפו שורה חדשה עם אותו Blind ID.",
        "",
        "גיליון Preservation_FixedTemplate: ריק כרגע. לא נוצרו שורות כי לא נמצא ייצוא Train/Dev ללא Test.",
        "",
        "סימון תיוג: כל תשובה היא תיוג אנושי רק אם בוצעה בידי אדם. אל תעתיקו תשובות של מודל לשורות אלה.",
    ]
    for line in instructions:
        readme.append([line])
    readme.column_dimensions["A"].width = 120
    readme["A1"].font = Font(bold=True, size=13)

    out_path = out_dir / "human_labeling_workbook.xlsx"
    wb.save(out_path)

    key_path = out_dir / "key.json"
    key_path.write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "workbook_sheets": wb.sheetnames,
        "rows": {
            "narrative_labels": len(unique),
            "pairs_original_fewshot": len(chosen),
            "pairs_available_train_dev": len(pairs),
            "evidence_marking_texts": len(audit_texts),
            "fixed_template": 0,
        },
        "dedupe": dedupe_stats,
        "loader_audit": {
            "cohort_rows_tv": load_audit.cohort_rows_tv,
            "corpus_rows_tv": load_audit.corpus_rows_tv,
            "excluded_no_rewrite": len(load_audit.excluded_cohort_rows),
            "split_counts": load_audit.split_counts,
        },
        "sample_seed": PAIR_SAMPLE_SEED,
        "source_sha256": {
            "external100": hashlib.sha256(Path(args.external100).read_bytes()).hexdigest(),
            "blind_batch": hashlib.sha256(Path(args.blind_batch).read_bytes()).hexdigest(),
            "audit_texts": hashlib.sha256(Path(args.audit_texts).read_bytes()).hexdigest(),
        },
        "blindness_limits": [
            "Texts may contain author names or identifying phrases; the annotator must report them.",
            "Audit texts S01-S30 were read by the auditor in earlier sessions, so blindness is partial.",
            "Pair sample comes from Train/Dev only; Test was never loaded by this script.",
        ],
    }
    (out_dir / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"workbook": str(out_path), "key": str(key_path), "rows": manifest["rows"]}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--external100", required=True, type=Path)
    parser.add_argument("--blind-batch", required=True, type=Path, dest="blind_batch")
    parser.add_argument("--audit-texts", required=True, type=Path, dest="audit_texts")
    parser.add_argument("--cohort", required=True, type=Path)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path, dest="out_dir")
    build(parser.parse_args())


if __name__ == "__main__":
    main()
