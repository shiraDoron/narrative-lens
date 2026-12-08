from experiments.algorithm_selection.compare_facet_annotations import compare


def _span(text, key):
    start = text.index("claim")
    return {"start": start, "end": start + len("claim"), key: "claim"}


def test_comparison_uses_anchored_spans_and_separates_noise_levels():
    facets = ("facts", "stance", "entities", "attribution", "values", "responsibility",
              "causality", "numbers", "negation", "modality", "intensity", "irony")
    texts = {f"T{i:03d}": "A claim remains attributed." for i in range(20)}
    pair_by_blind = {blind: f"P{i:03d}" for i, blind in enumerate(texts)}
    packet = {"sources": [{"blind_id": bid, "text": text} for bid, text in texts.items()]}
    codex = {
        "blind_to_source_labels": True,
        "blind_to_authors": True,
        "facets": list(facets),
        "sources": [{"pair_id": pair_by_blind[bid], "facets": {
            facet: {"status": "present", "spans": [_span(text, "text")]}
            for facet in facets
        }} for bid, text in texts.items()],
    }
    review = {
        "packet_sha256": "packet-hash", "source_count": 20, "source_ids": list(texts),
        "reviews": [{"blind_id": bid, "facets": {
            facet: {"status": "present", "spans": [_span(text, "quote")]}
            for facet in facets
        }} for bid, text in texts.items()],
    }
    clarification = {"packet_sha256": "packet-hash", "rows": [{
        "blind_id": bid,
        "removable_text_noise": {"status": "absent", "spans": []},
        "phrase_level_stylistic_rhetorical_cues": {"spans": [_span(text, "quote")]},
        "statistical_feature_level_candidates": {"status": "unreviewed"},
    } for bid, text in texts.items()]}
    prior_roles = {"sources": [{"blind_id": bid, "noise": {"status": "unknown"}}
                              for bid in texts]}

    result = compare(packet, "packet-hash", codex, review, clarification, prior_roles,
                     pair_by_blind)

    assert result["facets"]["facts"]["known_status_agreement"] == 1
    assert result["facets"]["facts"]["micro_character_jaccard"] == 1
    assert result["text_level_noise_model2_counts"] == {"absent": 20}
    assert result["phrase_level_style_or_rhetorical_cue_sources"] == 20
    assert result["statistical_feature_level_shortcut_status_counts"] == {"unreviewed": 20}

    # Unknown can cite inconclusive evidence without being relabeled present.
    codex["sources"][0]["facets"]["facts"]["status"] = "unknown"
    review["reviews"][0]["facets"]["facts"]["status"] = "unknown"
    result = compare(packet, "packet-hash", codex, review, clarification,
                     prior_roles, pair_by_blind)
    assert result["facets"]["facts"]["status_pairs"]["unknown|unknown"] == 1


def test_comparison_rejects_unanchored_spans():
    # The comparator's primitive is deliberately strict about exact Unicode offsets.
    from experiments.algorithm_selection.compare_facet_annotations import _positions

    try:
        _positions("A claim remains.", [{"start": 2, "end": 7, "quote": "wrong"}], "quote")
    except ValueError as exc:
        assert "anchored" in str(exc)
    else:
        raise AssertionError("Expected invalid anchor to fail")
