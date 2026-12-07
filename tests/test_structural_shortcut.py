import json

import numpy as np
from scipy.sparse import csr_matrix

from neutralization.extraction_stability import normalize, settings
from neutralization.structural_shortcut import (
    content_views, dropout_values, preservation_flags, suppress, suppression_basis,
)
from neutralization.template_structure import FIELDS


def test_suppression_removes_training_cross_covariance():
    x = csr_matrix([[1, 0, 3], [2, 0, 0], [3, 0, 3], [4, 1, 1]])
    mask = np.array([[0, 1], [0, 1], [1, 1], [1, 1]])
    basis = suppression_basis(x, mask)
    assert basis.shape == (3, 1)
    np.testing.assert_allclose(suppress(x, basis, 1).T @ (mask - mask.mean(axis=0)),
                               np.zeros((3, 2)), atol=1e-10)
    np.testing.assert_allclose(suppress(x, basis, 0), x.toarray())


def test_grounded_views_abstain_and_dropout_leaves_source_untouched():
    fields = dict.fromkeys(FIELDS) | {"claim": "a real phrase"}
    original = "Here is a real phrase."
    rep = {"claims": [{"evidence": original, "claim_owner": ["invented"], "values": ["real"]}]}
    views = content_views(original, fields, rep)
    assert views["values_flat"] == "a real phrase"
    assert views["fixed_null"].count("nullslot") == 12
    assert views["evidence_only"] == original
    assert "invented" not in views["structured_evidence"]
    assert "field_values real" in views["structured_evidence"]
    assert dropout_values(fields, np.random.default_rng(7), 1) == ""
    assert fields["claim"] == "a real phrase"


def test_preservation_flags_compare_tokens_and_counts():
    d = preservation_flags("Jane Roe said 9 people did not vote.", "Ten people voted.")
    assert d["numbers"]["removed"] == ["9"]
    assert d["name_entity_candidates"]["removed"] == ["jane roe"]
    assert d["negation"]["removed"] == ["not"]
    assert d["attribution"]["removed"] == ["said"]


def test_prompt_interventions_keep_field_definitions_and_canonicalize_aliases():
    field_list = ", ".join(FIELDS)
    grammar = " ".join(json.dumps(f) for f in FIELDS)
    prompt = ("Use JSON with " + field_list +
              ". Default to null unless the passage supports\nthe specific field. Cause requires explicit causality.")
    variants = settings({"prompt": prompt, "grammar": grammar})
    reversed_prompt, reversed_grammar, _ = variants["reverse_prompt_order"]
    alias_prompt, alias_grammar, aliases = variants["renamed_keys"]
    assert ", ".join(reversed(FIELDS)) in reversed_prompt
    assert reversed_grammar == grammar
    assert "Cause requires explicit causality." in alias_prompt
    assert "cause_effect" in alias_grammar
    assert variants["rephrased_null_rule"][0] != prompt
    payload = dict.fromkeys(aliases.values()) | {aliases["claim"]: "A brief phrase"}
    mask = normalize(json.dumps(payload), "A sentence longer than five words.", aliases)
    assert set(mask) == set(FIELDS)
    assert [f for f, present in mask.items() if present] == ["claim"]
