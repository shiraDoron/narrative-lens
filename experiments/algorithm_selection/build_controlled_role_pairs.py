"""Build a local, blinded review packet for controlled narrative-role pairs.

The annotation input is read only for exact evidence spans and opaque source
IDs. Variant text and review notes must be supplied in a private local plan.
The script never publishes row-level material and refuses outputs outside
``local/``. It does not train a classifier or read author, topic, narrative,
Development, or Test data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

FUNCTION_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "because", "as", "at",
    "by", "for", "from", "in", "into", "of", "on", "to", "with", "without",
    "is", "are", "was", "were", "be", "been", "being", "do", "does", "did",
    "have", "has", "had", "can", "could", "will", "would", "should", "may",
    "might", "must", "not", "no", "this", "that", "these", "those", "it", "its",
    "he", "she", "they", "we", "you", "i", "his", "her", "their", "our", "your",
    "who", "which", "what", "when", "where", "while", "than", "then", "there",
}
TOKEN_RE = re.compile(r"\b[\w]+(?:['’][\w]+)?\b", re.UNICODE)
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def _read_json(path: Path) -> Any:
    if "local" not in path.parts:
        raise ValueError("All input files must remain under local/")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def surface_features(text: str) -> dict[str, float | int]:
    """Return descriptive surface proxies, not semantic or causal measures."""
    tokens = [match.group(0).lower() for match in TOKEN_RE.finditer(text)]
    sentences = [part for part in SENTENCE_RE.split(text.strip()) if part.strip()]
    punctuation = sum(not char.isalnum() and not char.isspace() for char in text)
    function_count = sum(token in FUNCTION_WORDS for token in tokens)
    unique = len(set(tokens))
    return {
        "token_count": len(tokens),
        "sentence_count": len(sentences),
        "mean_tokens_per_sentence": round(len(tokens) / max(len(sentences), 1), 4),
        "function_word_count": function_count,
        "function_word_share": round(function_count / max(len(tokens), 1), 4),
        "type_token_ratio": round(unique / max(len(tokens), 1), 4),
        "punctuation_count": punctuation,
        "punctuation_per_token": round(punctuation / max(len(tokens), 1), 4),
        "contraction_count": len(re.findall(r"\b\w+['’](?:t|s|re|ve|ll|d|m)\b", text, re.I)),
    }


def _extract_units(bundle: dict[str, Any]) -> dict[tuple[str, str], str]:
    units: dict[tuple[str, str], str] = {}
    for source in bundle["sources"]:
        blind_id = source["blind_id"]
        for unit in source["units"]:
            key = (blind_id, unit["evidence_unit_id"])
            if key in units:
                raise ValueError("Duplicate evidence unit")
            units[key] = unit["evidence_quote"]
    return units


def validate_inputs(bundle: dict[str, Any], plan: dict[str, Any]) -> list[dict[str, Any]]:
    if plan.get("schema_version") != "controlled-pairs-ai-pilot-v1":
        raise ValueError("Unsupported local pair-plan schema")
    units = _extract_units(bundle)
    pairs = plan["pairs"]
    keys = [(item["blind_id"], item["unit_id"]) for item in pairs]
    if len(pairs) != 29 or len(set(keys)) != len(keys) or set(keys) != set(units):
        raise ValueError("Plan must cover the 29 frozen pilot units exactly once")
    allowed = {"style_only", "narrative_only", "carrier_only", "joint_style_narrative"}
    if any(item["condition"] not in allowed for item in pairs):
        raise ValueError("Unknown intervention condition")
    for item in pairs:
        source = units[(item["blind_id"], item["unit_id"])]
        if not source.strip() or not item["variant_text"].strip():
            raise ValueError("Source and variant text must be non-empty")
        item["source_text"] = source
        item["source_sha256"] = hashlib.sha256(source.encode("utf-8")).hexdigest()
        item["variant_sha256"] = hashlib.sha256(item["variant_text"].encode("utf-8")).hexdigest()
        item["source_features"] = surface_features(source)
        item["variant_features"] = surface_features(item["variant_text"])
    actual_counts = Counter(item["condition"] for item in pairs)
    if dict(actual_counts) != plan["conditions"]:
        raise ValueError("Condition counts differ from the frozen protocol")
    return pairs


def aggregate(
    pairs: list[dict[str, Any]],
    self_review: dict[str, Any],
    feature_review: dict[str, Any] | None = None,
) -> dict[str, Any]:
    by_condition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    review_map = {
        (row["blind_id"], row["unit_id"]): row for row in self_review["reviews"]
    }
    pair_keys = {(item["blind_id"], item["unit_id"]) for item in pairs}
    if set(review_map) != pair_keys:
        raise ValueError("AI self-review and pair plan must cover the same units")
    for pair in pairs:
        review = review_map[(pair["blind_id"], pair["unit_id"])]
        old, new = pair["source_features"], pair["variant_features"]
        feature_deltas = {
            key: round(float(new[key]) - float(old[key]), 4)
            for key in old
        }
        pair["feature_deltas"] = feature_deltas
        pair["self_review"] = review
        by_condition[pair["condition"]].append(pair)
    result: dict[str, Any] = {
        "experiment_id": "EXP-CONTEXT-ROLE-CONTROLS-PILOT-029",
        "annotation_status": "AI self-review only; not independent or human validated",
        "source_count": 20,
        "unit_count": len(pairs),
        "synthetic_pair_count": len(pairs),
        "condition_counts": {},
        "surface_proxies": [
            "token_count", "sentence_count", "mean_tokens_per_sentence",
            "function_word_count", "function_word_share", "type_token_ratio",
            "punctuation_count", "punctuation_per_token", "contraction_count",
        ],
        "source_encoding_artifact_pairs_excluded_from_clean_gate": 1,
        "human_validation_complete": False,
        "classifier_trained": False,
        "development_or_test_access": False,
        "rights_status": "Per-item redistribution/derivative-use rights are not recorded; source excerpts and variants remain local.",
    }
    for condition, members in sorted(by_condition.items()):
        eligible = Counter(item["self_review"]["clean_control_gate"] for item in members)
        deltas = defaultdict(list)
        for item in members:
            for key, value in item["feature_deltas"].items():
                deltas[key].append(value)
        result["condition_counts"][condition] = {
            "n": len(members),
            "ai_self_review_gate": dict(eligible),
            "pairs_with_any_raw_form_count_change": sum(
                any(item["feature_deltas"][key] != 0 for key in (
                    "sentence_count", "function_word_count", "punctuation_count", "contraction_count"
                )) for item in members
            ),
            "pairs_with_any_lexical_or_normalized_rate_change": sum(
                any(item["feature_deltas"][key] != 0 for key in (
                    "token_count", "mean_tokens_per_sentence", "function_word_share",
                    "type_token_ratio", "punctuation_per_token"
                )) for item in members
            ),
            "median_surface_delta": {
                key: round(statistics.median(values), 4) for key, values in deltas.items()
            },
        }
    result["interpretation"] = (
        "A small set of synthetic, source-anchored perturbations for independent human review. "
        "AI self-review is not validation. Surface proxies describe form only; they do not establish "
        "narrative preservation or identify Noise, Signal, or Carrier reliably."
    )
    if feature_review is not None:
        feature_units = feature_review.get("units", [])
        feature_keys = {(u["blind_id"], u["unit_id"]) for u in feature_units}
        if len(feature_units) != 29 or feature_keys != pair_keys:
            raise ValueError("Feature-role review must cover 29 unique pilot units")
        result["ai_feature_role_counts"] = {
            "units_with_surface_form_cues": sum(bool(u["surface_style_features"]) for u in feature_units),
            "units_with_narrative_content_cues": sum(bool(u["narrative_features"]) for u in feature_units),
            "units_with_carrier_cues": sum(bool(u["carrier_features"]) for u in feature_units),
            "units_with_hybrid_or_context_sensitive_cues": sum(
                bool(u.get("hybrid_or_context_sensitive_cues")) for u in feature_units
            ),
            "unit_count": len(feature_units),
            "interpretation": "Overlapping AI-coded presence counts; not human labels and not prevalence estimates.",
        }
    return result


def write_workbook(blind_rows: list[dict[str, Any]], path: Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.worksheet.datavalidation import DataValidation
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("Install the repository dev extra to create the local workbook") from exc

    wb = Workbook()
    readme = wb.active
    readme.title = "Instructions"
    readme.sheet_view.showGridLines = False
    readme.column_dimensions["A"].width = 2.0
    readme.column_dimensions["B"].width = 110
    readme["B2"] = "Blind review of controlled text pairs"
    readme["B2"].font = Font(name="Aptos", size=14, bold=True, color="233B50")
    readme["B2"].border = Border(bottom=Side(style="thin", color="9FB5C1"))
    readme["B3"] = "Instructions"
    instructions = [
        "Each pair contains an original evidence excerpt and a synthetic controlled edit. The order A/B is randomized.",
        "These are research stimuli, not source publications or verified factual summaries. Do not treat edits as claims about real people or events.",
        "For each dimension, mark Same, Changed, or Unclear. Use the notes field to identify the exact wording supporting your judgment.",
        "Assess stance, responsibility, values, claim strength, attribution, causality, and facts/context separately.",
        "Mark any phrase that carries narrative evidence, any Carrier needed to interpret it, and any separable Noise. Leave Noise blank when none is evident; use Unclear when uncertain.",
        "Do not infer source identity, intervention class, or whether an edit was intended. This workbook contains no AI judgments or classifier predictions.",
        "Source excerpts and generated edits are restricted to this local review packet pending item-level rights confirmation.",
    ]
    for row, text in enumerate(instructions, start=5):
        readme.cell(row, 2, f"{row-4}. {text}")
        readme.cell(row, 2).alignment = Alignment(wrap_text=True, vertical="top")
        readme.row_dimensions[row].height = 36
    sheet = wb.create_sheet("Review")
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "C6"
    sheet.auto_filter.ref = f"B5:S{5+len(blind_rows)}"
    sheet.column_dimensions["A"].width = 2.0
    widths = [14, 58, 58, 15, 15, 15, 15, 15, 15, 17, 17, 27, 27, 27, 27, 25, 25, 42]
    for idx, width in enumerate(widths, start=2):
        sheet.column_dimensions[chr(64+idx)].width = width
    sheet["B2"] = "Controlled pair review"
    sheet["B2"].font = Font(name="Aptos", size=14, bold=True, color="233B50")
    sheet["B2"].border = Border(bottom=Side(style="thin", color="9FB5C1"))
    sheet["B3"] = "Review"
    headers = [
        "Pair ID", "Text A", "Text B", "Stance", "Responsibility", "Values",
        "Claim strength", "Attribution", "Causality", "Facts/context", "Style/register",
        "Signal span A", "Signal span B", "Carrier span A", "Carrier span B",
        "Noise in A", "Noise in B", "Evidence and notes",
    ]
    header_fill = PatternFill("solid", fgColor="233B50")
    for col, value in enumerate(headers, start=2):
        cell = sheet.cell(5, col, value)
        cell.fill = header_fill
        cell.font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    sheet.row_dimensions[5].height = 30
    status_validation = DataValidation(type="list", formula1='"Same,Changed,Unclear"', allow_blank=True)
    noise_validation = DataValidation(type="list", formula1='"Present,Absent,Unclear,Unreviewed"', allow_blank=True)
    sheet.add_data_validation(status_validation)
    sheet.add_data_validation(noise_validation)
    for row_number, item in enumerate(blind_rows, start=6):
        values = [item["pair_id"], item["text_a"], item["text_b"]] + [None]*8 + [None]*7
        for col, value in enumerate(values, start=2):
            cell = sheet.cell(row_number, col, value)
            cell.font = Font(name="Aptos", size=10, color="202020")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        for col in range(5, 13):
            status_validation.add(sheet.cell(row_number, col))
        noise_validation.add(sheet.cell(row_number, 17))
        noise_validation.add(sheet.cell(row_number, 18))
        sheet.row_dimensions[row_number].height = 112
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.save(path)


def build(
    annotation_path: Path,
    plan_path: Path,
    review_path: Path,
    out_dir: Path,
    seed: int,
    feature_path: Path | None = None,
) -> dict[str, Any]:
    if "local" not in out_dir.parts:
        raise ValueError("Output directory must remain under local/")
    bundle = _read_json(annotation_path)
    plan = _read_json(plan_path)
    self_review = _read_json(review_path)
    feature_review = _read_json(feature_path) if feature_path else None
    pairs = validate_inputs(bundle, plan)
    result = aggregate(pairs, self_review, feature_review)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    order = list(range(len(pairs)))
    rng.shuffle(order)
    blind_rows = []
    private_rows = []
    key_rows = []
    for number, index in enumerate(order, start=1):
        item = pairs[index]
        pair_id = f"R{number:02d}"
        swap = bool(rng.getrandbits(1))
        a, b = (item["variant_text"], item["source_text"]) if swap else (item["source_text"], item["variant_text"])
        blind_rows.append({"pair_id": pair_id, "text_a": a, "text_b": b})
        private_rows.append({**item, "pair_id": pair_id, "blind_order_swapped": swap})
        key_rows.append({"pair_id": pair_id, "blind_id": item["blind_id"], "unit_id": item["unit_id"], "condition": item["condition"]})
    workbook_path = out_dir / "blind_human_review.xlsx"
    write_workbook(blind_rows, workbook_path)
    private_pairs_path = out_dir / "private_pairs.json"
    pair_key_path = out_dir / "private_pair_key.csv"
    aggregate_path = out_dir / "aggregate.json"
    private_pairs_path.write_text(json.dumps(private_rows, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    pair_key_path.write_text(
        "pair_id,blind_id,unit_id,condition\n" + "".join(
            f"{r['pair_id']},{r['blind_id']},{r['unit_id']},{r['condition']}\n" for r in key_rows
        ), encoding="utf-8")
    aggregate_path.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    code_path = Path(__file__).resolve()
    manifest = {
        "experiment_id": result["experiment_id"],
        "annotation_status": result["annotation_status"],
        "source_count": 20,
        "unit_count": 29,
        "seed": seed,
        "human_workbook": workbook_path.name,
        "public_analysis_script": "experiments/algorithm_selection/build_controlled_role_pairs.py",
        "public_analysis_script_sha256": hashlib.sha256(code_path.read_bytes()).hexdigest(),
        "input_hashes": {
            "annotation_bundle": hashlib.sha256(annotation_path.read_bytes()).hexdigest(),
            "variant_plan": hashlib.sha256(plan_path.read_bytes()).hexdigest(),
            "ai_self_review": hashlib.sha256(review_path.read_bytes()).hexdigest(),
            **({"feature_role_review": hashlib.sha256(feature_path.read_bytes()).hexdigest()} if feature_path else {}),
        },
        "rights": "Item-level reuse/derivative rights not recorded; all source-based files remain local.",
        "privacy": "Workbook and row-level inputs contain source-derived text; do not commit or upload.",
        "output_hashes": {
            workbook_path.name: hashlib.sha256(workbook_path.read_bytes()).hexdigest(),
            private_pairs_path.name: hashlib.sha256(private_pairs_path.read_bytes()).hexdigest(),
            pair_key_path.name: hashlib.sha256(pair_key_path.read_bytes()).hexdigest(),
            aggregate_path.name: hashlib.sha256(aggregate_path.read_bytes()).hexdigest(),
        },
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--self-review", type=Path, required=True)
    parser.add_argument("--feature-review", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261210)
    args = parser.parse_args()
    result = build(args.annotations, args.plan, args.self_review, args.out_dir, args.seed, args.feature_review)
    print(json.dumps({"experiment_id": result["experiment_id"], "source_count": 20, "unit_count": 29, "conditions": result["condition_counts"]}, indent=2))


if __name__ == "__main__":
    main()
