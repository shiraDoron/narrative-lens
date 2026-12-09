"""Synthetic safeguards for the Train-only author-representation diagnostic."""

from types import SimpleNamespace

import numpy as np

from experiments.algorithm_selection import run_author_representation_ablation as probe


def test_style_proxies_have_fixed_finite_schema() -> None:
    values = probe.style_features("Well, perhaps this works. Does it? Let's see!")
    assert values.shape == (66,)
    assert np.isfinite(values).all()


def test_probe_uses_all_sources_and_shared_closed_set_folds(monkeypatch) -> None:
    sources = []
    for i in range(20):
        author = f"author-{i % 2}"
        label = ("Left-wing", "Right-wing")[i % 2]
        text = f"Writer {i % 2} argues about housing policy {i}; however, perhaps it changes."
        pair = SimpleNamespace(author=author, label=label, original=text,
                              few_shot=text.replace("however", "and yet"))
        mask = np.zeros(12)
        mask[i % 4] = 1
        sources.append(SimpleNamespace(pair=pair, mask=mask))
    monkeypatch.setattr(probe, "load_verified_sources", lambda *_: sources)
    result = probe.run(None, None)
    assert result["n"] == 20
    assert result["author_groups"] == 2
    assert result["folds"] == 5
    assert set(result["metrics"]) == {
        "Style proxies|Original", "Style proxies|Few-Shot",
        "Content TF-IDF|Original", "Content TF-IDF|Few-Shot",
        "Style + Content + Structure|Original",
        "Style + Content + Structure|Few-Shot", "Structure mask|Shared",
    }
    assert all(metric["n"] == 20 for metric in result["metrics"].values())
