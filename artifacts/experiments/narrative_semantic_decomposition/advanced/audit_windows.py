"""Audit external candidate windows using content-independent corpus bindings."""
import collections,json,random,re
from pathlib import Path
from evidence_v2 import build,VOICE,QUOTE,VALUES,STATE,RESP,MODAL
HERE=Path(__file__).resolve().parent
B=HERE.parent/'local'
SOURCE=HERE.parents[1]/'narrative_aware_noise'/'local'/'external_dev'/'pool.jsonl'

def run():
    corpus={r['id']:r for r in map(json.loads,SOURCE.read_text(encoding='utf-8').splitlines())}
    windows=[json.loads(x) for x in (B/'supplementary_windows.jsonl').read_text(encoding='utf-8').splitlines()]
    prior=set(json.loads((B/'supplementary_batch_map.json').read_text()).values())
    assert len(corpus)==100 and len(windows)==79
    issues=collections.Counter()
    cases=[]
    for r in windows:
        original=corpus[r['id']]
        body=original['body']
        a,b=r['start'],r['end']
        text=r['text']
        assert body[a:b]==text and original['split']=='development'
        k=build(r['id'],text)
        flags=[]
        boilerplate=lambda span:bool(re.search(r'creators syndicate|multicultural media broadcast owner',span,re.I))
        if boilerplate(text):
            flags.append('publisher_footer_or_author_signature')
        if re.match(r'^(?:they|he|she|it|but|however|these|those|this|that)\b',text,re.I):
            flags.append('opening_antecedent_or_contrast')
        if not re.search(r'[.!?]["\u201d\u2019)]*\s*$',text):
            flags.append('incomplete_punctuation')
        if any(s['role']!='author_voice_candidate' for s in k['sentences']) and not any(s['stance'].startswith('explicit') for s in k['sentences']):
            flags.append('quoted_or_reported_voice_not_resolved')
        if not any(p.search(text) for p in (VALUES,STATE,RESP,MODAL)):
            flags.append('no_supported_facet_cue')
        issues.update(flags)
        cases.append(dict(id=r['id'],author=r['author'],date=original['date'],url=original['url'],text=text,
             before_context=body[:a].split('\n\n')[-2] if a and '\n\n' in body[:a] else body[:a],
             after_context=body[b:].strip().split('\n\n')[0],
             flags=flags,proposed=None,human_verified=False))
    rng=random.Random(1208)
    sample=[r for a in sorted({r['author'] for r in cases}) for r in rng.sample([r for r in cases if r['author']==a and r['id'] not in prior],2)]
    rng.shuffle(sample)
    for i,r in enumerate(sample,1):
        r['review_id']=f'C{i:02}'
    work=HERE/'local'
    (work/'window_audit.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in cases),encoding='utf-8')
    sample=[r for r in sample if 'publisher_footer_or_author_signature' not in r['flags']]
    for r in sample:
        for k in ('before_context','after_context'):
            if re.search(r'creators syndicate|multicultural media broadcast owner',r[k],re.I):
                r[k]=''
    (work/'new_context_blind.jsonl').write_text(''.join(json.dumps({k:r[k] for k in ('review_id','text','before_context','after_context')},ensure_ascii=False)+'\n' for r in sample),encoding='utf-8')
    (work/'new_context_key.json').write_text(json.dumps({r['review_id']:r['id'] for r in sample}),encoding='utf-8')
    (HERE/'external_audit.json').write_text(json.dumps(dict(articles=len(corpus),windows=len(windows),
        articles_without_qualifying_window=len(corpus)-len(windows),flags=issues,unflagged=sum(not r['flags'] for r in cases),
        context_packet=len(sample)),indent=2),encoding='utf-8')

if __name__=='__main__':
    run()
