import pytest

from fixed_template_review import FIELDS, cue_scan, parse_ultra, sentence_spans


def rendered(values):
    return "\n\n".join(" ".join(f"{f.capitalize()}: {values.get(f, 'unspecified')}." for f in group)
                       for group in (FIELDS[:4], FIELDS[4:9], FIELDS[9:]))


def test_parse_ultra_checks_boundaries_and_recovers_all_fields():
    text = rendered({"topic": "Taxes", "claim": "Dr. Lee said 23%", "actors": "Dr. Lee"})
    fields = parse_ultra(text)
    assert tuple(fields) == FIELDS
    assert fields["claim"] == "Dr. Lee said 23%"
    assert fields["values"] is None
    with pytest.raises(ValueError):
        parse_ultra(text.replace("Support: ", "Unexpected: "))


def test_literal_check_returns_offsets_and_missing_digit_counts():
    original = "The report found 23%. Another observer cited 23%."
    row = {"original": original, "fields": {"claim": "found 23%", "cause": None},
           "soft": "The report found 23%.", "ultra": "The report found a rate."}
    checks = cue_scan(row)
    lo, hi = checks["fields"]["claim"]["span"]
    assert original[lo:hi] == "found 23%"
    assert checks["numbers"] == {"soft": ["23%"], "ultra": ["23%", "23%"]}
    assert checks["fields"]["cause"]["status"] == "empty"
    assert sentence_spans(original)[-1][1] == len(original)
