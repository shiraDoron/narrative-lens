"""Label-free semantic decomposition and evidence interface."""
import re

GROUPS=('claims','owner','stance','values','responsibility','state','causal','legitimacy','modality','negation','sarcasm','evidence')
REPORT=set('say write claim argue tell assert allege report contend warn suggest ask announce maintain'.split())
APPROVE=set('support approve welcome praise endorse commend agree defend favor'.split())
OPPOSE=set('oppose reject condemn criticize dispute mock ridicule blame attack deny'.split())
LEX={
 'values':'freedom liberty equality equity justice fairness security safety democracy tradition rights welfare prosperity dignity',
 'responsibility':'blame responsibility responsible fault accountable duty obligation cause',
 'state':'government congress court federal state regulation subsidy tax ban fund enforce legislature administration',
 'causal':'because therefore cause lead result since consequently due'
 ' prevent produce enable',
 'legitimacy':'legitimate illegitimate lawful unlawful constitutional unconstitutional legal illegal right justified authority',
 'modality':'may might could would should must possibly probably apparently perhaps seem likely allege'
}

def representation(text,doc):
    features={k:[] for k in GROUPS}
    claims=[]
    quotation=[(m.start(1),m.end(1)) for m in re.finditer(r'"([^"]+)"|“([^”]+)”',text) if m.group(1)]
    quotation.extend((m.start(1),m.end(1)) for m in re.finditer(r'“([^”]+)”',text))
    for i,sent in enumerate(doc.sents):
        preds=[t for t in sent if t.pos_ in ('VERB','AUX') and t.dep_ in ('ROOT','ccomp','advcl','conj','xcomp','relcl')]
        for pred in preds:
            nodes=sorted([t for t in pred.subtree if not t.is_punct],key=lambda t:t.i)
            if not nodes:
                continue
            own=[t for t in pred.children if t.dep_ in ('nsubj','nsubjpass','csubj')]
            parent=next((t for t in pred.ancestors if t.lemma_.lower() in REPORT),None)
            quoted=any(a<=pred.idx<b for a,b in quotation)
            if quoted and parent is None:
                parent=next((t for t in sent if t.lemma_.lower() in REPORT and not any(a<=t.idx<b for a,b in quotation)),None)
            owner_role='attributed' if parent is not None else 'unresolved_quote' if quoted else 'author_voice_candidate'
            owner_tokens=[t for t in parent.children if t.dep_ in ('nsubj','nsubjpass')] if parent is not None else []
            source_owner=[t.text for t in owner_tokens]
            anchors=lambda ts:[[t.idx,t.idx+len(t)] for t in ts]
            terms={t.lemma_.lower() for t in nodes}
            local={t.lemma_.lower() for t in pred.children}|{pred.lemma_.lower()}
            stance='unresolved'
            if owner_role=='author_voice_candidate':
                stance='endorses_or_evaluates' if local&APPROVE else 'opposes_or_criticizes' if local&OPPOSE else 'asserts_or_describes'
            elif parent is not None:
                if parent.lemma_.lower() in APPROVE:
                    stance='endorsement_candidate'
                elif parent.lemma_.lower() in OPPOSE:
                    stance='rejection_candidate'
            lo,hi=nodes[0].idx,nodes[-1].idx+len(nodes[-1])
            claim=dict(predicate=pred.lemma_.lower(),claim_owner=source_owner,owner_role=owner_role,
                grammatical_subject=[t.text for t in own],author_stance=stance,span=[lo,hi],evidence=text[lo:hi],
                negated=any(t.dep_=='neg' for t in pred.children),
                uncertainty=sorted(local&set(LEX['modality'].split())),quoted=quoted)
            claim['anchors']={'owner':anchors(owner_tokens),
                              'stance':anchors([pred] if local&(APPROVE|OPPOSE) else []),
                              'negation':anchors([t for t in pred.children if t.dep_=='neg'])}
            for facet,lex in LEX.items():
                hits=sorted(terms&set(lex.split()))
                claim[facet]=hits
                features[facet].extend(hits)
                claim['anchors'][facet]=anchors([t for t in nodes if t.lemma_.lower() in hits])
            irony=bool(re.search(r'\b(?:what a|sure|of course|as if|supposedly)\b',sent.text,re.I) or sent.text.endswith('?'))
            claim['sarcasm_candidate']=irony
            claim['anchors']['sarcasm']=[[sent.start_char,sent.end_char]] if irony else []
            features['claims'].extend([claim['predicate'],pred.dep_.lower()])
            features['owner'].append(owner_role)
            features['stance'].append(stance)
            features['negation'].append('negated' if claim['negated'] else 'no_scoped_negation')
            if irony:
                features['sarcasm'].append('rhetorical_candidate')
            features['evidence'].extend(['opening' if i==0 else 'later','short' if len(nodes)<12 else 'long'])
            claims.append(claim)
    return dict(features=features,claims=claims)


def serialize(rep,omit=None):
    terms=[f'sem_{g}_{v}' for g,values in rep['features'].items() if g!=omit for v in values]
    return ' '.join(terms) or 'sem_empty'


def evidence_contract(rep):
    """Attach exact evidence and ordinal support per populated facet."""
    for claim in rep['claims']:
        span = claim['span']
        claim['component_evidence'] = {}
        component_keys = {'claim':'predicate','owner':'claim_owner','stance':'author_stance',
                          'values':'values','responsibility':'responsibility','state':'state',
                          'causal':'causal','legitimacy':'legitimacy','modality':'uncertainty',
                          'negation':'negated','sarcasm':'sarcasm_candidate'}
        for name, key in component_keys.items():
            v = claim[key]
            resolved = bool(v) and v != 'unresolved'
            strength = ('explicit_span' if name == 'claim' else 'heuristic_cue') if resolved else 'unresolved'
            claim['component_evidence'][name] = dict(span=span if resolved else None, anchors=claim.get('anchors',{}).get(name,[]), support=strength)
    return rep


def analyze_text(text, nlp):
    return evidence_contract(representation(text, nlp(text)))
