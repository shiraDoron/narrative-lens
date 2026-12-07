from collections import Counter

import pytest

from experiments.selective_neutralization.sampling import select_train_pilot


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
