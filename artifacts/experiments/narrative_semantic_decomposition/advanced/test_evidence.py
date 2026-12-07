import unittest
from evidence_v2 import build,neutralized,token_roles,gate_candidates
class ProtectionTests(unittest.TestCase):
    def test_polarity(self):
        a=build('a','I reject that the new tax protects workers.')
        b=build('b','I endorse that the new tax protects workers.')
        self.assertEqual(a['sentences'][0]['stance'],'explicit_rejection')
        self.assertEqual(b['sentences'][0]['stance'],'explicit_endorsement')
        self.assertTrue(a['abstain'] and b['abstain'])
    def test_report(self):
        x='Morgan said "The new tax may not help," but I disagree.'
        a=build('a',x)
        self.assertEqual(a['sentences'][0]['owner'],'Morgan')
        self.assertEqual(a['sentences'][0]['role'],'direct_quote')
        self.assertTrue(a['sentences'][0]['facets']['negation'])
        self.assertEqual(x[slice(*a['sentences'][0]['owner_span'])],'Morgan')
    def test_quoted_first_person_is_not_author_commitment(self):
        s='Morgan says "I endorse repeal," but I disagree.'
        m=build('x',s)
        self.assertEqual([c['role'] for c in m['commitments']],['rejects'])
        self.assertEqual(m['sentences'][0]['owner'],'Morgan')
        self.assertTrue(m['abstain'])
    def test_reporting_marker_after_quote(self):
        text='"I endorse repeal," Morgan said.'
        m=build('x',text)
        self.assertEqual(m['sentences'][0]['owner'],'Morgan')
        self.assertEqual(text[slice(*m['sentences'][0]['scope_candidate'])],'"I endorse repeal,"')
        self.assertFalse(m['commitments'])
    def test_indirect(self):
        a=build('a','Morgan says taxes help.')
        self.assertEqual(a['sentences'][0]['role'],'indirect_report_candidate')
    def test_identical_vocabulary_reversed_commitment(self):
        a='I endorse tax relief; I reject higher fees.'
        b='I reject tax relief; I endorse higher fees.'
        self.assertCountEqual(a.lower().split(),b.lower().split())
        pa,pb=build('a',a),build('b',b)
        self.assertEqual([x['role'] for x in pa['commitments']],['endorses','rejects'])
        self.assertEqual([x['role'] for x in pb['commitments']],['rejects','endorses'])
        self.assertTrue(pa['abstain'] and pb['abstain'])
        self.assertTrue(any(x['role']=='explicit_author_commitment' for x in token_roles(a,pa)))
    def test_gate_preserves_protected_content(self):
        m=build('x','In this article, I reject the proposal.')
        result=gate_candidates(m,[{'span':[0,15],'score':.9},{'span':[18,25],'score':.99}])
        self.assertEqual(len(result['allow']),1)
        self.assertEqual(result['blocked'][0]['reason'],'protected_evidence_or_uncertain_context')
    def test_wrapper(self):
        x='In this article, I reject the repeal.'
        a=build('a',x)
        self.assertEqual(neutralized(x,a),'I reject the repeal.')
        self.assertFalse(a['abstain'])
    def test_wrapper_removal_preserves_case(self):
        x='In this article, iPhone sales fell.'
        self.assertEqual(neutralized(x,build('x',x)),'iPhone sales fell.')
    def test_invalid_threshold_cannot_allow_low_score(self):
        mask=build('x','In this article, I reject the proposal.')
        for minimum in (float('nan'),float('inf'),-1,1.1):
            with self.subTest(minimum=minimum), self.assertRaises(ValueError):
                gate_candidates(mask,[{'span':[0,15],'score':.1}],minimum)
    def test_number_cues_have_exact_offsets(self):
        text='In 2016, the rate was 2.7% and 1,200 people agreed.'
        mask=build('x',text)
        spans=mask['sentences'][0]['facets']['numbers']
        self.assertEqual([text[slice(*entry['span'])] for entry in spans],['2016','2.7%','1,200'])
        self.assertTrue(mask['abstain'])
if __name__=='__main__':
    unittest.main()
