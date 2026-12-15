from experiments.algorithm_selection.build_blind_preservation_packets import (
    CONDITIONS,
    PER_CONDITION,
    reviewer_rows,
    select_disjoint_pairs,
)


def _candidates():
    return {
        condition: [
            {"pair_id": f"source-{index}", "original": f"original {index}",
             "transformed": f"candidate {condition} {index}"}
            for index in range(PER_CONDITION * len(CONDITIONS))
        ]
        for condition in CONDITIONS
    }


def test_selection_is_deterministic_disjoint_and_balanced():
    selected = select_disjoint_pairs(_candidates())
    assert len(selected) == PER_CONDITION * len(CONDITIONS)
    assert len({item["pair_id"] for item in selected}) == len(selected)
    assert {condition: sum(item["condition"] == condition for item in selected)
            for condition in CONDITIONS} == {condition: PER_CONDITION for condition in CONDITIONS}
    assert selected == select_disjoint_pairs(_candidates())


def test_reviewer_packets_share_pairs_but_randomize_order_and_orientation():
    selected = select_disjoint_pairs(_candidates())
    reviewer_a = reviewer_rows(selected, "A")
    reviewer_b = reviewer_rows(selected, "B")
    assert {item["source_pair_id"] for item in reviewer_a} == {item["source_pair_id"] for item in reviewer_b}
    assert [item["pair_id"] for item in reviewer_a] == [f"R{index:03d}" for index in range(1, 25)]
    assert [item["source_pair_id"] for item in reviewer_a] != [item["source_pair_id"] for item in reviewer_b]
    assert any(item["original_side"] != other["original_side"]
               for item, other in zip(reviewer_a, reviewer_b, strict=True))


def test_insufficient_disjoint_sources_fails_closed():
    candidates = _candidates()
    candidates[CONDITIONS[-1]] = candidates[CONDITIONS[-1]][:1]
    try:
        select_disjoint_pairs(candidates)
    except ValueError as error:
        assert "Insufficient eligible Train sources" in str(error)
    else:
        raise AssertionError("expected insufficient-source failure")
