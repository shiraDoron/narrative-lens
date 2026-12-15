import pytest

from experiments.algorithm_selection.audit_signal_carrier_failures import span_coverage


def test_span_coverage_uses_union_and_validates_exact_source_offsets():
    text = "abcdefghij"
    spans = [
        {"start": 1, "end": 5, "text": "bcde"},
        {"start": 4, "end": 8, "text": "efgh"},
    ]
    assert span_coverage(text, spans) == pytest.approx(0.7)


def test_span_coverage_rejects_wrong_text_and_invalid_offsets():
    with pytest.raises(ValueError, match="does not match"):
        span_coverage("abcdef", [{"start": 0, "end": 2, "text": "zz"}])
    with pytest.raises(ValueError, match="Invalid annotation span"):
        span_coverage("abcdef", [{"start": -1, "end": 2, "text": "ab"}])
