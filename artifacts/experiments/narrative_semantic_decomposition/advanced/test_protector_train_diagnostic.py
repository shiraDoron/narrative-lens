from protector_train_diagnostic import diagnose


def test_diagnostic_distinguishes_absence_from_allowed_wrapper():
    result = diagnose(["Plain protected text.", "In this article, I reject it."])
    assert result["texts"] == 2
    assert result["candidate_spans"] == 1
    assert result["texts_with_candidates"] == 1
    assert result["allowed"] == 1
    assert result["abstentions"] == 1
    assert result["edits"] == 1
    assert result["whole_source_blocked"] == 2
    assert result["protected_tokens"] < result["tokens"]
