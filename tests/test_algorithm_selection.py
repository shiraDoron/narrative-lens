import hashlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from experiments.algorithm_selection.run_nested import (
    C_FIXED,
    Candidate,
    FAMILY_ORDER,
    candidates,
    combined_matrix,
    parse_ultra,
    split_features,
    Source,
)
from neutralization.data.loader import Pair
from neutralization.semantic_decomposition.anchored_evidence import extract_anchored_evidence
from neutralization.semantic_decomposition.semantic_mask import protected_spans
from experiments.algorithm_selection.run_llm_pilot import (
    ARMS, build_prompt, distinct_query_hash_counts, representation,
)


class AlgorithmSelectionTests(unittest.TestCase):
    def test_query_hash_summary_returns_counts_not_individual_hashes(self):
        records = [
            {"arm": "Original", "prompt_sha256": "first-private-hash"},
            {"arm": "Original", "prompt_sha256": "second-private-hash"},
            {"arm": "Original", "prompt_sha256": "first-private-hash"},
        ]
        counts = distinct_query_hash_counts(records)
        self.assertEqual(counts["Original"], 2)
        self.assertEqual(counts["Few-Shot"], 0)
        self.assertNotIn("first-private-hash", str(counts))
        self.assertNotIn("second-private-hash", str(counts))

    def test_published_pilot_omits_individual_input_hashes(self):
        root = Path(__file__).resolve().parents[1] / "results" / "algorithm_selection"
        result = (root / "llm_combined_pilot.json").read_bytes()
        manifest = json.loads((root / "EXP-LLM-COMBINED-001.manifest.json").read_text(encoding="utf-8-sig"))
        self.assertNotIn("input_hashes", json.loads(result))
        normalized = result.replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(normalized).hexdigest(), manifest["result"]["sha256"])
        windows_checkout = normalized.replace(b"\n", b"\r\n")
        self.assertEqual(hashlib.sha256(windows_checkout.replace(b"\r\n", b"\n")).hexdigest(),
                         manifest["result"]["sha256"])

    def test_ultra_parser_keeps_empty_fields_distinct(self):
        sections = [
            "Topic: tax. Claim: unspecified. Position: voters should decide. Support: 12 votes.",
            "Values: unspecified. Actors: Morgan. Responsibility: unspecified. Cause: unspecified. Framing: report.",
            "Legitimacy: unspecified. Qualifications: may change. Conclusion: unspecified. Priority: unspecified.",
        ]
        parsed = parse_ultra("\n\n".join(sections))
        self.assertEqual(parsed["topic"], "tax")
        self.assertIsNone(parsed["claim"])
        self.assertEqual(parsed["support"], "12 votes")
        self.assertEqual(len(parsed), 13)

    def test_candidate_grid_is_fixed_before_training_and_nested(self):
        grid = candidates()
        self.assertEqual(C_FIXED, 1.0)
        self.assertEqual(tuple(dict.fromkeys(c.family for c in grid)), FAMILY_ORDER)
        self.assertEqual(sum(c.family == "Combined Method" for c in grid), 18)
        self.assertEqual(sum(c.family == "Content and Mask" for c in grid), 2)

    def test_numeric_and_attributed_evidence_is_a_protection_cue(self):
        text = 'Morgan said "The measure may cost 20 dollars."'
        representation = extract_anchored_evidence(text)
        self.assertEqual(protected_spans(representation), [text])

    def test_llm_arms_change_the_actual_query_representation(self):
        text = "Morgan said the policy may affect 20 families."
        source = SimpleNamespace(
            pair=SimpleNamespace(original=text, few_shot="It may affect twenty families.", label="Left-wing"),
            soft="Topic: public policy. Claim: a policy may affect 20 families.",
            values="public policy affect 20 families",
            mask=[1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0],
            evidence=extract_anchored_evidence(text),
        )
        views = {arm: representation(source, arm) for arm in ARMS}
        self.assertEqual(len(views), 7)
        self.assertGreaterEqual(len(set(views.values())), 6)
        self.assertNotEqual(views["Original"], views["Combined Method"])
        prompt = build_prompt("Combined Method", [], views["Combined Method"])
        self.assertIn("Query representation (Combined Method)", prompt)
        self.assertIn("Morgan said the policy may affect 20 families.", prompt)

    def test_feature_cache_separates_distinct_held_out_sets(self):
        train = []
        for i, (author, label) in enumerate((("a", "Left-wing"), ("a", "Left-wing"),
                                              ("b", "Left-wing"), ("b", "Left-wing"),
                                              ("c", "Right-wing"), ("c", "Right-wing"),
                                              ("d", "Right-wing"), ("d", "Right-wing"))):
            text = f"I support this public policy and shared rights for group {author} item {i}."
            pair = Pair(f"cache-train-{i}", author, label, "train", text, text)
            train.append(Source(pair, text, "", text, np.zeros(13),
                                extract_anchored_evidence(text)))
        test_a = Source(Pair("cache-test-a", "e", "Left-wing", "train", "Public policy supports rights.", "Public policy supports rights."),
                        "", "", "policy rights", np.zeros(13), extract_anchored_evidence("Public policy supports rights."))
        test_b1 = Source(Pair("cache-test-b1", "f", "Right-wing", "train", "Public policy denies rights.", "Public policy denies rights."),
                         "", "", "policy rights", np.zeros(13), extract_anchored_evidence("Public policy denies rights."))
        test_b2 = Source(Pair("cache-test-b2", "g", "Right-wing", "train", "Public policy protects rights.", "Public policy protects rights."),
                         "", "", "policy rights", np.zeros(13), extract_anchored_evidence("Public policy protects rights."))
        first = split_features(train, [test_a])
        first["test_texts"] = [test_a]
        second = split_features(train, [test_b1, test_b2])
        second["test_texts"] = [test_b1, test_b2]
        candidate = Candidate("Combined Method", "cache-test", {
            "C": 1.0, "strength": 0.5, "noise_quantile": 0.9, "mask_weight": 0.5})
        self.assertEqual(combined_matrix(first, candidate)["test"].shape[0], 1)
        self.assertEqual(combined_matrix(second, candidate)["test"].shape[0], 2)


if __name__ == "__main__":
    unittest.main()
