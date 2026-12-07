"""Evidence spans and conservative semantic protection, independent of model labels."""
import math
import re

QUOTE=re.compile(r'"[^"\n]+"|\u201c[^\u201d\n]+\u201d')
VOICE=re.compile(r"\b(?P<speaker>[A-Z][\w-]*(?:\s+[A-Z][\w-]*){0,2}|I|[Tt]he author)\s+(?P<verb>(?:(?:does|did|do)\s+not\s+)?(?:said|says?|argued?|argues?|claimed?|claims?|rejected?|rejects?|endorsed?|endorses?|disputed?|disputes?|denied?|denies?|warned?|warns?|agreed?|agrees?|questioned?|questions?))\b")
MODAL=re.compile(r"\b(?:may|might|could|would|must|should|possibly|perhaps|allegedly|probably)\b",re.I)
NEG=re.compile(r"\b(?:not|never|no|cannot)\b|n['\u2019]t\b",re.I)
CAUSAL=re.compile(r"\b(?:because|therefore|as a result|due to|led to)\b",re.I)
VALUES=re.compile(r"\b(?:equal rights|justice|freedom|liberty|security|unfair|fairness|democracy|legitimate|unlawful)\b",re.I)
RESP=re.compile(r"\b(?:blame|responsib\w+|fault|accountab\w+|duty)\b",re.I)
STATE=re.compile(r"\b(?:government|congress|federal|court|legislature|tax|regulat\w+)\b",re.I)
TIME=re.compile(r"\b(?:yesterday|tomorrow|last (?:year|week|month)|next (?:year|week|month)|in [12]\d{3})\b",re.I)
NUMBER=re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?:\s*%)?(?!\w)")
IRONY=re.compile(r"\b(?:sarcastically|supposedly|as if|what a surprise|yeah, right)\b",re.I)
WRAPPER=re.compile(r"^(?:In this column|In this article|In this piece),\s*",re.I)
LEGIT=re.compile(r"\b(?:legitimate|illegitimate|lawful|unlawful|constitutional|illegal|justified)\b",re.I)
COMMIT=re.compile(r"\b(?:I|[Tt]he author)\s+(?P<verb>(?:(?:does|did|do)\s+not\s+)?(?:reject(?:s|ed)?|endorse(?:s|d)?|dispute(?:s|d)?|deny|denies|denied|disagree(?:s|d)?|agree(?:s|d)?|question(?:s|ed)?|doubt(?:s|ed)?))\b")
WORD=re.compile(r"\b[\w'’-]+\b")
BREAK=re.compile(r"(?<=[.!?])\s+(?=[A-Z\u201c\"])")

def cue(pattern,text,base=0):
    return [dict(span=[base+m.start(),base+m.end()],support='literal_cue') for m in pattern.finditer(text)]

def build(source_id,text):
    quotes=[list(m.span()) for m in QUOTE.finditer(text)]
    boundaries=[0,*[m.end() for m in BREAK.finditer(text) if not any(q[0]<m.start()<q[1] for q in quotes)],len(text)]
    sentences=[]
    for a,b in zip(boundaries,boundaries[1:]):
        s=text[a:b]
        if not s.strip():
            continue
        marker=next((m for m in VOICE.finditer(s) if not any(x<=a+m.start()<y for x,y in quotes)),None)
        owner=None
        stance='unresolved'
        scope=None
        local_quotes=[p for p in quotes if a<=p[0]<b]
        if marker and not any(x<=a+marker.start()<y for x,y in local_quotes):
            owner=marker['speaker']
            verb=marker['verb'].casefold()
            if owner.casefold() in ('i','the author'):
                if ' not ' in verb:
                    stance='explicit_withholding'
                elif verb.startswith(('reject','disput','deni')):
                    stance='explicit_rejection'
                elif verb.startswith(('endors','agre')):
                    stance='explicit_endorsement'
                elif verb.startswith(('question','warn')):
                    stance='explicit_qualification'
            scope=local_quotes[0] if len(local_quotes)==1 else [a+marker.end(),b] if not local_quotes else None
        facets={k:cue(p,s,a) for k,p in dict(modality=MODAL,negation=NEG,causal=CAUSAL,values=VALUES,
                                            responsibility=RESP,state=STATE,legitimacy=LEGIT,time=TIME,
                                            numbers=NUMBER,sarcasm=IRONY).items()}
        for nm in facets['negation']:
            nm['scope_candidate']=[nm['span'][0],b]
            nm['support']='scope_unresolved'
        role='direct_quote' if local_quotes else 'indirect_report_candidate' if owner and owner.casefold() not in ('i','the author') else 'author_voice_candidate'
        sentences.append(dict(span=[a,b],quote_spans=local_quotes,role=role,owner=owner,
            owner_span=[a+marker.start('speaker'),a+marker.end('speaker')] if marker and owner else None,
            stance=stance,cue_span=[a+marker.start('verb'),a+marker.end('verb')] if marker and owner else None,
            scope_candidate=scope,facets=facets,
            support='explicit_cue' if owner else 'unresolved'))
    suspect=[]
    prefix=WRAPPER.match(text)
    if prefix and text[prefix.end():].strip() and not any(a<prefix.end() for a,b in quotes):
        suspect.append(dict(span=list(prefix.span()),score=.9,role='editorial_wrapper',owner=None,
                            stance='unresolved',reason='isolated publication metadiscourse'))
    commitments=[]
    matches=[m for m in COMMIT.finditer(text) if not any(a<=m.start()<b for a,b in quotes)]
    for i,m in enumerate(matches):
        end=next((s['span'][1] for s in sentences if s['span'][0]<=m.start()<s['span'][1]),len(text))
        if i+1<len(matches):
            end=min(end,matches[i+1].start())
        verb=m['verb'].casefold()
        value=('withholds' if ' not ' in verb else 'rejects' if verb.startswith(('reject','disput','den','disagre'))
               else 'qualifies' if verb.startswith(('question','doubt')) else 'endorses')
        commitments.append(dict(span=[m.end(),end],cue_span=list(m.span('verb')),
                                role=value,support='explicit_cue',target_resolution='local_clause_candidate'))
    cut=suspect[0]['span'][1] if suspect else 0
    return dict(id=source_id,protected=[[cut,len(text)]] if text else [],suspect=suspect,
                sentences=sentences,commitments=commitments,offset_unit='unicode_character',abstain=not bool(suspect))

def neutralized(text,mask):
    if mask['abstain']:
        return text
    a,b=mask['suspect'][0]['span']
    assert a==0 and all(x>=b for x,_ in mask['protected'])
    return text[b:] if text[b:] else text


def token_roles(text,mask):
    out=[]
    for m in WORD.finditer(text):
        a,b=m.span()
        s=next((s for s in mask['sentences'] if s['span'][0]<=a<s['span'][1]),None)
        c=next((c for c in mask['commitments'] if c['span'][0]<=a<c['span'][1]),None)
        quoted=any(x<=a<y for x,y in s['quote_spans']) if s else False
        suspect=any(x<=a<y for x,y in (t['span'] for t in mask['suspect']))
        role=('suspect_wrapper' if suspect else 'quoted_protected' if quoted else 'explicit_author_commitment'
              if c else 'indirect_report_protected' if s and s['role']=='indirect_report_candidate'
              else 'author_voice_candidate_protected' if s and s['role']=='author_voice_candidate' else 'unresolved_protected')
        out.append(dict(span=[a,b],role=role,owner=s['owner'] if s else None,
                        stance=c['role'] if c else 'unresolved',support='explicit_cue' if c else 'unresolved'))
    return out


def gate_candidates(mask, candidates, minimum=.85):
    """Gate Model 1's scored spans without depending on its implementation."""
    if not math.isfinite(minimum) or not 0<=minimum<=1:
        raise ValueError('Invalid minimum score')
    allowed=[]
    blocked=[]
    for candidate in candidates:
        a,b=candidate['span']
        if not 0<=a<b or not 0<=candidate['score']<=1:
            raise ValueError('Invalid span or score')
        overlaps=any(a<y and x<b for x,y in mask['protected'])
        licensed=any(x<=a<b<=y for x,y in (r['span'] for r in mask['suspect']))
        if overlaps:
            blocked.append(dict(candidate=candidate,reason='protected_evidence_or_uncertain_context'))
        elif not licensed:
            blocked.append(dict(candidate=candidate,reason='outside_supported_wrapper'))
        elif candidate['score']<minimum:
            blocked.append(dict(candidate=candidate,reason='below_threshold'))
        else:
            allowed.append(candidate)
    return dict(allow=allowed,blocked=blocked,abstain=not allowed)
