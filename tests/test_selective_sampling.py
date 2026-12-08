from collections import Counter

import pytest

from experiments.selective_neutralization.sampling import select_train_pilot, select_train_pilot_blind


def test_balanced_pilot_is_independent_of_input_order():
    rows = [(f"{author}-{index}", f"author-{author}") for author in range(9) for index in range(11)]
    rows = rows[:96]
    chosen = select_train_pilot(rows)
    assert chosen == select_train_pilot(list(reversed(rows)))
    assert len(chosen) == len(set(chosen)) == 20
    authors = dict(rows)
    counts = Counter(authors[source] for source in chosen)
    assert sorted(counts.values()) == [2] * 7 + [3] * 2


def test_refuses_missing_or_duplicated_source():
    rows = [(f"{author}-{index}", f"author-{author}") for author in range(9) for index in range(11)][:96]
    with pytest.raises(ValueError, match="96 unique"):
        select_train_pilot(rows[:-1])
    with pytest.raises(ValueError, match="96 unique"):
        select_train_pilot([*rows[:-1], rows[0]])


def test_blind_packet_selection_uses_frozen_source_ids_not_blind_ids():
    source_rows = [(f"source-{author}-{index}", f"author-{author}")
                   for author in range(9) for index in range(11)][:96]
    expected_sources = select_train_pilot(source_rows)
    # Reversible permutation makes blind-ID ordering intentionally unrelated
    # to the source-ID hash ordering.
    records = [(source, author, f"T{95-index:03d}")
               for index, (source, author) in enumerate(source_rows)]
    chosen_blind = select_train_pilot_blind(records)
    blind_by_source = {source: blind for source, _, blind in records}
    assert chosen_blind == [blind_by_source[source] for source in expected_sources]
    assert chosen_blind == select_train_pilot_blind(list(reversed(records)))
    assert {source for source, _, blind in records if blind in chosen_blind} == set(expected_sources)
    assert chosen_blind != select_train_pilot([(blind, author) for _, author, blind in records])


def test_blind_sampler_rejects_invalid_mapping():
    rows = [(f"source-{author}-{index}", f"author-{author}", f"T{author*11+index:03d}")
            for author in range(9) for index in range(11)][:96]
    with pytest.raises(ValueError, match="unique"):
        select_train_pilot_blind(rows[:-1])
    with pytest.raises(ValueError, match="unique"):
        select_train_pilot_blind([*rows[:-1], (rows[0][0], rows[0][1], "duplicate")])
