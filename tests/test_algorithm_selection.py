import unittest

from experiments.algorithm_selection.run_nested import (
    C_FIXED,
    FAMILY_ORDER,
    candidates,
    parse_ultra,
)
from neutralization.semantic_decomposition.anchored_evidence import extract_anchored_evidence
from neutralization.semantic_decomposition.semantic_mask import protected_spans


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


if __name__ == "__main__":
    unittest.main()
