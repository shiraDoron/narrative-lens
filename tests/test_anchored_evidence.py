import unittest

from neutralization.semantic_decomposition.anchored_evidence import (
    evidence_text,
    extract_anchored_evidence,
)


class AnchoredEvidenceTests(unittest.TestCase):
    def test_anchors_are_exact_and_keep_number_negation_modality_and_attribution(self):
        text = 'Morgan said, "I do not support the bill; it may cost 12.5%." A plain report followed.'
        rep = extract_anchored_evidence(text)
        for anchor in rep["anchors"]:
            self.assertEqual(text[anchor["start"]:anchor["end"]], anchor["text"])
        self.assertEqual(rep["anchors"][0]["text"], text[:text.index(" A plain")])
        cues = set(rep["anchors"][0]["cues"])
        self.assertTrue({"attribution", "negation", "modality", "numbers", "quotes"} <= cues)
        self.assertIn("12.5%", evidence_text(rep))
        self.assertIn("do not", evidence_text(rep))

    def test_non_evidence_is_not_invented_or_rewritten(self):
        text = "Prices changed in 2020. The account says the policy might fail."
        rep = extract_anchored_evidence(text)
        self.assertTrue(rep["anchors"])
        self.assertTrue(all(a["text"] in text for a in rep["anchors"]))
        self.assertEqual(evidence_text(rep), " ".join(a["text"] for a in rep["anchors"]))

    def test_no_cue_abstains_without_creating_evidence(self):
        rep = extract_anchored_evidence("A report appeared on Tuesday.")
        self.assertTrue(rep["abstain"])
        self.assertEqual(rep["anchors"], [])


if __name__ == "__main__":
    unittest.main()
