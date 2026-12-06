from neutralization.template_structure import FIELDS, TOKENS, representations, structured, ultra_value


def test_structure_abstains_on_missing_duplicate_or_labelled_evidence():
    source = "The board declined. The board declined. The council may object. The left-wing speaker objected."
    cached = {"claims": [
        {"evidence": "The board declined."},
        {"evidence": "The council agreed."},
        {"evidence": "The left-wing speaker objected."},
        {"evidence": "The council may object.", "claim_owner": ["council", "board"], "modality": ["may"]},
    ]}
    record, = structured(source, cached)
    span = record["claim_candidate"]
    assert source[span.start:span.end] == span.text
    assert record["claim_owner"] == ["council"]
    assert record["modality"] == ["may"]
    assert record["main_claim_status"] is None


def test_layout_controls_keep_values_or_token_count_as_specified():
    fields = dict.fromkeys(FIELDS)
    fields["claim"] = "They didn't agree; uncertainty remains"
    ultra = " ".join(f"{f.capitalize()}: {ultra_value(v) if v else 'unspecified'}." for f, v in fields.items())
    args = ("The writer did not claim that.", fields, ultra, {}, 7, ["sample", "input"])
    variants = representations(*args)
    assert variants == representations(*args)
    assert sorted(TOKENS.findall(ultra)) == sorted(TOKENS.findall(variants["shuffled_fields"]))
    assert len(TOKENS.findall(variants["random_matched_length"])) == len(TOKENS.findall(ultra))
    assert variants["values_flat"] == "They did not agree, uncertainty remains"
