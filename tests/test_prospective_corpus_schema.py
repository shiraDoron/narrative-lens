import json
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

from neutralization.data.corpus_schema import (
    FACETS,
    U_CODEBOOK,
    CorpusValidationError,
    audit_ut_coverage,
    convert_workbooks,
    validate_span,
    validate_status_span,
    main,
)


def _book(path: Path, sheet: str, headers: list[str], rows: list[list[object]]) -> None:
    workbook = Workbook()
    ws = workbook.active
    ws.title = sheet
    for _ in range(4):
        ws.append([])
    ws.append([None, *headers])
    for row in rows:
        ws.append([None, *row])
    workbook.save(path)


def _synthetic_inputs(tmp_path: Path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    text = "Policy X did not reduce costs."
    topic = tmp_path / "topic.xlsx"
    narrative = tmp_path / "narrative.xlsx"
    evidence = tmp_path / "evidence.xlsx"
    topic_rows, narrative_rows, evidence_rows = [], [], []
    evidence_headers = [
        "Evidence blind ID", "Original text", "Evidence unit ID", "Evidence unit type",
        "Evidence context code (U)", "Neutral context summary", "Facet", "Facet status",
        "Evidence quote", "Start offset (0-based)", "End offset (exclusive)", "Signal status",
        "Carrier status", "Textual-noise candidate", "Confidence (1-3)", "Rationale",
        "Review status", "Reviewer code", "Review date",
    ]
    sig = {name: choices[0] for name, choices in U_CODEBOOK.fields}
    for i, split in enumerate(("train", "evaluation"), 1):
        topic_rows.append([f"T{i}", text, "T4 Economy", None, None, 3, "Policy X", "grounded", "Complete", "R1", "2026-12-10"])
        narrative_rows.append([f"N{i}", text, "Clear", "Left-wing", None, "Authorial voice", 3,
                              "did not reduce costs", "Grounded", "Complete", "R2", "2026-12-10"])
        for facet in FACETS:
            present = facet == "negation"
            quote = "did not reduce costs" if present else None
            start = text.index(quote) if quote else None
            end = start + len(quote) if quote else None
            evidence_rows.append([
                f"E{i}", text, "unit-1", "claim", json.dumps(sig), "Policy outcome and cost claim",
                facet, "present" if present else "absent", quote, start, end,
                "present" if present else "absent", "present" if present else "absent",
                "unknown" if present else "absent", 3, "Synthetic test annotation", "Complete", "R3", "2026-12-10",
            ])
    _book(topic, "Review", ["Blind record ID", "Original text", "Primary topic", "Secondary topic 1",
                              "Secondary topic 2", "Confidence (1-3)", "Evidence quote", "Rationale",
                              "Review status", "Reviewer code", "Review date"], topic_rows)
    from openpyxl import load_workbook
    topic_wb = load_workbook(topic)
    topic_wb.create_sheet("Lists")["A1"] = "T4 Economy"
    topic_wb.save(topic)
    _book(narrative, "Review", ["Blind record ID", "Original text", "Framing status", "Primary narrative",
                                  "Secondary narrative", "Whose stance is expressed?", "Confidence (1-3)",
                                  "Evidence quote", "Rationale", "Review status", "Reviewer code", "Review date"],
          narrative_rows)
    _book(evidence, "Evidence", evidence_headers, evidence_rows)
    crosswalk = {
        "topic": {f"T{i}": {"source_id": f"S{i}", "author_id": f"A{i}", "article_id": f"P{i}", "split": split}
                  for i, split in enumerate(("train", "evaluation"), 1)},
        "narrative": {f"N{i}": {"source_id": f"S{i}", "author_id": f"A{i}", "article_id": f"P{i}", "split": split}
                      for i, split in enumerate(("train", "evaluation"), 1)},
        "evidence": {f"E{i}": {"source_id": f"S{i}", "author_id": f"A{i}", "article_id": f"P{i}", "split": split}
                     for i, split in enumerate(("train", "evaluation"), 1)},
    }
    return topic, narrative, evidence, crosswalk


def test_u_codebook_has_explicit_unknown_and_stable_signature():
    values = {name: choices[-2] for name, choices in U_CODEBOOK.fields}
    assert U_CODEBOOK.signature_id(values) == U_CODEBOOK.signature_id(dict(reversed(list(values.items()))))
    values[next(iter(values))] = "not-a-code"
    with pytest.raises(CorpusValidationError):
        U_CODEBOOK.validate(values)


def test_quote_offsets_use_unicode_codepoints_and_require_exact_match():
    assert validate_span("😀 no", "no", 2, 4) == (2, 4)
    assert validate_status_span("absent", None, None, None, "x") is None
    with pytest.raises(CorpusValidationError):
        validate_span("😀 no", "no", 1, 3)
    with pytest.raises(CorpusValidationError):
        validate_status_span("unknown", "x", 0, 1, "x")


def test_converter_joins_blind_passes_preserves_roles_and_checks_author_split(tmp_path):
    inputs = _synthetic_inputs(tmp_path)
    result = convert_workbooks(topic_path=inputs[0], narrative_path=inputs[1],
                               evidence_path=inputs[2], crosswalk=inputs[3])
    assert result["schema_version"] == "prospective-annotations-v1"
    assert len(result["records"]) == 2
    record = next(item for item in result["records"] if item["source_id"] == "S1")
    assert set(record["facets"]) == set(FACETS)
    assert record["facets"]["negation"]["spans"][0]["text"] == "did not reduce costs"
    assert record["signal"][0]["status"] == "present"
    assert record["carrier"][0]["status"] == "present"
    assert record["textual_noise_candidate"][0]["status"] == "unknown"

    bad = inputs[3]
    bad["topic"]["T2"]["author_id"] = "A1"
    with pytest.raises(CorpusValidationError, match="mapping differs"):
        convert_workbooks(topic_path=inputs[0], narrative_path=inputs[1],
                          evidence_path=inputs[2], crosswalk=bad)


def test_cli_writes_private_fingerprinted_output_and_coverage(tmp_path, monkeypatch):
    topic, narrative, evidence, crosswalk = _synthetic_inputs(tmp_path)
    crosswalk_path = tmp_path / "crosswalk.json"
    crosswalk_path.write_text(json.dumps(crosswalk), encoding="utf-8")
    local = tmp_path / "local"
    output, coverage = local / "annotations.json", local / "coverage.json"
    monkeypatch.setattr(sys, "argv", [
        "corpus_schema", "--topic", str(topic), "--narrative", str(narrative),
        "--evidence", str(evidence), "--crosswalk", str(crosswalk_path),
        "--out", str(output), "--coverage-out", str(coverage),
    ])
    assert main() == 0
    converted = json.loads(output.read_text(encoding="utf-8"))
    report = json.loads(coverage.read_text(encoding="utf-8"))
    assert converted["manifest"]["record_count"] == 2
    assert set(converted["manifest"]["input_sha256"]) == {
        "topic_workbook", "narrative_workbook", "evidence_workbook", "private_crosswalk",
    }
    assert report["n_ut_cells"] == 2


def test_converter_rejects_bad_spans_split_mismatch_and_missing_facets(tmp_path):
    topic, narrative, evidence, crosswalk = _synthetic_inputs(tmp_path)
    # Corrupt one existing evidence workbook by changing the first present quote.
    wb = __import__("openpyxl").load_workbook(evidence)
    sheet = wb["Evidence"]
    for r in range(2, sheet.max_row + 1):
        if sheet.cell(r, 9).value == "present":
            sheet.cell(r, 10).value = "wrong quote"
            break
    wb.save(evidence)
    with pytest.raises(CorpusValidationError, match="quote and offsets"):
        convert_workbooks(topic_path=topic, narrative_path=narrative,
                          evidence_path=evidence, crosswalk=crosswalk)


def test_converter_rejects_test_split_unknown_topic_and_eval_codebook_extension(tmp_path):
    topic, narrative, evidence, crosswalk = _synthetic_inputs(tmp_path)
    crosswalk["evidence"]["E2"]["split"] = "test"
    with pytest.raises(CorpusValidationError, match="forbidden split"):
        convert_workbooks(topic_path=topic, narrative_path=narrative,
                          evidence_path=evidence, crosswalk=crosswalk)

    topic, narrative, evidence, crosswalk = _synthetic_inputs(tmp_path / "other")
    from openpyxl import load_workbook
    wb = load_workbook(topic)
    wb["Review"]["D6"] = "Invented topic"
    wb.save(topic)
    with pytest.raises(CorpusValidationError, match="controlled taxonomy"):
        convert_workbooks(topic_path=topic, narrative_path=narrative,
                          evidence_path=evidence, crosswalk=crosswalk)

    topic, narrative, evidence, crosswalk = _synthetic_inputs(tmp_path / "third")
    wb = load_workbook(evidence)
    sheet = wb["Evidence"]
    signature = {name: "new" for name, _ in U_CODEBOOK.fields}
    signature_json = json.dumps(signature)
    for row in range(2, sheet.max_row + 1):
        if sheet.cell(row, 2).value == "E2":
            sheet.cell(row, 6).value = signature_json
    wb.save(evidence)
    with pytest.raises(CorpusValidationError, match="held-out split"):
        convert_workbooks(topic_path=topic, narrative_path=narrative,
                          evidence_path=evidence, crosswalk=crosswalk)


def test_ut_coverage_reports_singletons_and_low_author_variation():
    signature = {"id": "u1"}
    records = [{"source_id": f"S{i}", "author_id": f"A{i}", "article_id": f"P{i}",
                "split": "train", "topic": {"primary": "T1"}, "u_signatures": [signature],
                "facets": {"stance": {"status": "present"}}, "signal": [], "carrier": [],
                "textual_noise_candidate": []} for i in (1, 2)]
    report = audit_ut_coverage(records)
    assert report["u_cardinality"]["train"]["fraction_singleton_signatures"] == 0
    cell = report["cells"][0]
    assert cell["n_authors"] == 2
    assert cell["sparse_author_coverage"] is True
    assert cell["low_between_author_evidence_variation"] is True
    records[1]["u_signatures"] = [{"id": "u2"}]
    report = audit_ut_coverage(records)
    assert report["u_cardinality"]["train"]["n_singleton_signatures"] == 2
    assert report["u_cardinality"]["train"]["fraction_ut_cells_with_single_source"] == 1
