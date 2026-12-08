import pytest

from neutralization.semantic_protection.selective import (
    Candidate,
    Evidence,
    EvidenceStatus,
    Facet,
    Judgment,
    Span,
    neutralize,
    protected_evidence,
    propose,
)


def assessment(text, fact):
    start = text.index(fact)
    evidence = {facet: Evidence(EvidenceStatus.ABSENT) for facet in Facet}
    evidence[Facet.FACTS] = Evidence(EvidenceStatus.PRESENT, (Span(start, start + len(fact), fact),))
    return evidence


def preserves_all(_original, _edited, _evidence):
    return {facet: Judgment.PRESERVED for facet in Facet}


def test_synthetic_local_filler_is_removed_without_changing_fact():
    text = "Well, The council approved 12 homes."
    out = neutralize(text, assessment(text, "The council approved 12 homes."), propose(text), preserves_all)
    assert out.text == "The council approved 12 homes."
    assert out.decisions[0].accepted


@pytest.mark.parametrize("protected", ["not", "12", "may", "Lee said", "because"])
def test_synthetic_narrative_spans_cannot_be_edited(protected):
    text = "Lee said the cost may not exceed 12 because of funding."
    start = text.index(protected)
    evidence = assessment(text, text)
    edit = Candidate(Span(start, start + len(protected), protected), "", "proposed")
    out = neutralize(text, evidence, [edit], preserves_all)
    assert out.text == text
    assert out.decisions[0].reason == "protected_evidence_overlap"


def test_intensity_change_is_rejected_by_independent_review():
    text = "The proposal failed!!!"
    evidence = assessment(text, "The proposal failed")

    def review(original, edited, _evidence):
        assert original == text
        assert edited == "The proposal failed!"
        return {facet: Judgment.CHANGED if facet == Facet.INTENSITY else Judgment.PRESERVED for facet in Facet}

    out = neutralize(text, evidence, propose(text), review)
    assert out.text == text
    assert out.decisions[0].reason == "review_changed_or_uncertain"


@pytest.mark.parametrize("changed", list(Facet))
def test_synthetic_review_rejects_each_narrative_dimension(changed):
    text = "Well, The council approved 12 homes."
    evidence = assessment(text, "The council approved 12 homes.")

    def review(original, edited, _evidence):
        judgments = preserves_all(original, edited, _evidence)
        judgments[changed] = Judgment.CHANGED
        return judgments

    out = neutralize(text, evidence, propose(text), review)
    assert out.text == text
    assert not out.decisions[0].accepted


def test_unknown_evidence_and_incomplete_review_both_abstain():
    text = "Well, The council approved 12 homes."
    evidence = assessment(text, "The council approved 12 homes.")
    evidence[Facet.IRONY] = Evidence(EvidenceStatus.UNKNOWN)
    out = neutralize(text, evidence, propose(text), lambda *_: pytest.fail("Must not review uncertain evidence"))
    assert out.text == text
    assert out.decisions[0].reason == "evidence_incomplete_or_uncertain"
    evidence[Facet.IRONY] = Evidence(EvidenceStatus.ABSENT)
    out = neutralize(text, evidence, propose(text), lambda *_: {Facet.FACTS: Judgment.PRESERVED})
    assert out.text == text
    assert out.decisions[0].reason == "review_changed_or_uncertain"


def test_unreviewed_facet_is_not_treated_as_absent():
    text = "The council approved 12 homes."
    evidence = assessment(text, "The council approved 12 homes.")
    evidence[Facet.INTENSITY] = Evidence(EvidenceStatus.UNREVIEWED)
    assert protected_evidence(text, evidence) is None


def test_combined_edits_are_reviewed_against_original_not_in_isolation():
    text = "Well, The proposal failed!!!"
    evidence = assessment(text, "The proposal failed")

    def review(original, edited, _evidence):
        judgments = preserves_all(original, edited, _evidence)
        if edited == "The proposal failed!":
            judgments[Facet.INTENSITY] = Judgment.UNKNOWN
        return judgments

    out = neutralize(text, evidence, propose(text), review)
    assert out.text == "The proposal failed!!!"
    assert [decision.accepted for decision in out.decisions] == [True, False]


def test_unanchored_or_mismatched_spans_raise():
    text = "Well, Facts matter."
    evidence = assessment(text, "Facts matter.")
    with pytest.raises(ValueError, match="Span must match"):
        neutralize(text, evidence, [Candidate(Span(0, 4, "Not!"), "", "opening")], preserves_all)
    evidence[Facet.NUMBERS] = Evidence(EvidenceStatus.PRESENT)
    with pytest.raises(ValueError, match="anchored"):
        neutralize(text, evidence, propose(text), preserves_all)


def test_no_factual_evidence_and_no_candidates_abstain():
    text = "Well, Facts matter."
    evidence = {facet: Evidence(EvidenceStatus.ABSENT) for facet in Facet}
    out = neutralize(text, evidence, propose(text), preserves_all)
    assert out.text == text
    assert out.decisions[0].reason == "evidence_incomplete_or_uncertain"
    out = neutralize(text, evidence, [], preserves_all)
    assert out.text == text
    assert not out.decisions
