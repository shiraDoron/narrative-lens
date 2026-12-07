import unittest
from types import SimpleNamespace

from experiments.algorithm_selection.run_nested import (
    C_FIXED,
    FAMILY_ORDER,
    candidates,
    parse_ultra,
)
from neutralization.semantic_decomposition.anchored_evidence import extract_anchored_evidence
from neutralization.semantic_decomposition.semantic_mask import protected_spans
from experiments.algorithm_selection.run_llm_pilot import ARMS, build_prompt, representation


class AlgorithmSelectionTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
