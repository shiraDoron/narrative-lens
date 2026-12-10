from experiments.algorithm_selection.audit_context_u_corpus_fit import _cell_summary


def test_context_topic_cells_require_author_and_source_repetition():
    rows = []
    signatures = {}
    for author_index in range(5):
        for source_index in range(2):
            pair_id = f"synthetic-{author_index}-{source_index}"
            rows.append({"pair_id": pair_id, "author": f"author-{author_index}",
                         "topic": "topic-a", "narrative_name": "Left-wing" if author_index < 3 else "Right-wing"})
            signatures[pair_id] = "context-1"
    result = _cell_summary(rows, signatures)
    assert result == {
        "n_ut_cells": 1,
        "singleton_ut_cells": 0,
        "ut_cells_with_multiple_authors": 1,
        "ut_cells_with_both_narrative_labels": 1,
        "ut_cells_meeting_5_author_2_distinct_source_floor": 1,
    }


def test_same_author_sources_do_not_satisfy_multi_author_cell():
    rows = [{"pair_id": f"p{i}", "author": "one-author", "topic": "topic-a",
             "narrative_name": "Left-wing" if i < 2 else "Right-wing"} for i in range(4)]
    result = _cell_summary(rows, {row["pair_id"]: "context-1" for row in rows})
    assert result["ut_cells_with_multiple_authors"] == 0
    assert result["ut_cells_with_both_narrative_labels"] == 1
    assert result["ut_cells_meeting_5_author_2_distinct_source_floor"] == 0
