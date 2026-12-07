import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build_human_labeling_workbook", ROOT / "experiments" / "neutralization" / "build_human_labeling_workbook.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_dedupe_keeps_first_occurrence_and_counts_overlap():
    external = [{"id": "D1", "text": "Same  text here."}, {"id": "D2", "text": "Other text."}]
    batch = [{"review_id": "E1", "text": "Same text here."}, {"review_id": "E2", "text": "New text."}]

    unique, stats = module.dedupe_external(external, batch)

    assert [r["source_id"] for r in unique] == ["D1", "D2", "E2"]
    assert stats["exact_duplicates_removed"] == 1
    assert stats["overlap_sources"] == {"external100<->blind_batch": 1}
    assert stats["unique_texts"] == 3


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "experiments" / "neutralization" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_ai_review_compare_maps_prior_codes_before_agreement():
    compare = _load("ai_review_compare")
    rows = [
        {"blind_id": "NL-1", "text": "A.", "ai_label": "Insufficient Evidence", "ai_confidence": "High", "verification": "Pending"},
        {"blind_id": "NL-2", "text": "B.", "ai_label": "Left-wing", "ai_confidence": "High", "verification": "Pending"},
    ]
    key = {"NL-1": {"source": "external100", "source_id": "D1"}, "NL-2": {"source": "blind_batch", "source_id": "B1"}}
    sources = {"external100:D1": "A.", "blind_batch:B1": "B."}
    prior = {"external100:D1": "U", "blind_batch:B1": "R"}

    report, _ = compare.compare(rows, key, sources, prior)

    assert report["text_mismatch_with_source"] == 0
    assert report["agreement_rate"] == 0.5
    assert report["confusion_ai_vs_prior"] == {
        "Insufficient Evidence|Insufficient Evidence": 1,
        "Left-wing|Right-wing": 1,
    }


def test_offset_mask_covers_only_tokens_inside_marked_span():
    recheck = _load("semantic_evidence_recheck")
    from semantic_audit_evaluate import tokenize

    tokens = tokenize("ab cd ef")
    mask = recheck.offset_mask(tokens, [(0, 5)])

    assert mask.tolist() == [True, True, False]


def test_recheck_cli_separates_private_details_from_aggregate(tmp_path, monkeypatch):
    recheck = _load("semantic_evidence_recheck")
    detailed = tmp_path / "local" / "semantic_audit" / "recheck.json"
    aggregate = tmp_path / "results" / "aggregate.json"
    result = {"n_texts_evaluated": 1, "per_text": [{"blind_id": "X", "tokens": 2}]}
    monkeypatch.setattr(recheck, "OUT", detailed)
    monkeypatch.setattr(recheck, "run", lambda *args, **kwargs: result)
    monkeypatch.setattr(sys, "argv", [
        "recheck", "--workbook", "unused.xlsx", "--key", "unused.json",
        "--aggregate-out", str(aggregate),
    ])

    recheck.main()

    assert json.loads(detailed.read_text(encoding="utf-8")) == result
    assert json.loads(aggregate.read_text(encoding="utf-8")) == {"n_texts_evaluated": 1}
