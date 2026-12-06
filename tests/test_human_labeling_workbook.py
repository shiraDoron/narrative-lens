import importlib.util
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
