"""Assemble local crossed-topic control candidates and blind review packages."""
from collections import Counter,defaultdict
from itertools import combinations
import json,random,re
from semantic import HERE,OLD,load
from select100 import LOCAL
TOPICS={
 'elections':r'\b(?:ballot|election|voters?|primary|campaign|midterms?)\b',
 'institutions':r'\b(?:court|constitutional|congress|lawsuit|senate|fcc)\b',
 'foreign_policy':r'\b(?:iran|china|war|nato|russia|israel|foreign)\b',
 'economy':r'\b(?:tax(?:es)?|wages?|market|federal debt|tariff|business)\b',
 'civil_rights':r'\b(?:discrimination|rights|immigration|immigrants|racial|lgbtq)\b',
 'education_health':r'\b(?:schools?|medical|covid|health|students?|vaccine)\b',
}

def topic(text):
    counts={k:len(re.findall(p,text,re.I)) for k,p in TOPICS.items()}
    return max(counts,key=counts.get) if any(counts.values()) else 'other'

def write(path,rows):
    path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')

def run():
    rows=[dict(id=r['id'],author=r['author'],label=r['label'],
            topic=topic(r['text']['Original']),text=r['text']['Original']) for r in load()[0] if r['split'] in ('train','val')]
    sets=defaultdict(list)
    for a,b in combinations(rows,2):
        same_label=a['label']==b['label']
        same_author=a['author']==b['author']
        same_topic=a['topic']==b['topic'] and a['topic']!='other'
        if same_author and not same_label: sets['same_author_different_narrative'].append((a,b))
        if not same_author and same_label: sets['different_author_same_narrative'].append((a,b))
        if same_topic and not same_label and not same_author: sets['same_topic_different_narrative'].append((a,b))
        if same_label and a['topic']!=b['topic'] and 'other' not in (a['topic'],b['topic']): sets['different_topic_same_narrative'].append((a,b))
    rng=random.Random(761)
    pool=[]
    for k,v in sorted(sets.items()):
        for a,b in rng.sample(v,min(3,len(v))):
            pool.append(dict(category=k,first=a,second=b))
    rng.shuffle(pool)
    write(LOCAL/'crossed_candidates_private.jsonl',pool)
    write(LOCAL/'crossed_candidates_blind.jsonl',[dict(id=f'X{i:03}',first=r['first']['text'],second=r['second']['text'])
                                                  for i,r in enumerate(pool,1)])
    def dist(k):
        result=defaultdict(Counter)
        for r in rows: result[r[k]][r['label']]+=1
        return result
    corpus=[r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']=='val']
    rng.shuffle(corpus)
    write(LOCAL/'preservation_blind.jsonl',[dict(review_id=f'P{i:03}',source=r['source'],candidate=r['rewrite'])
                                            for i,r in enumerate(corpus,1)])
    write(LOCAL/'preservation_key.jsonl',[dict(review_id=f'P{i:03}',source_id=r['source_id']) for i,r in enumerate(corpus,1)])
    win=[json.loads(l) for l in (LOCAL/'supplementary_blind.jsonl').read_text(encoding='utf-8').splitlines()]
    src=[json.loads(l) for l in (LOCAL/'external100_blind.jsonl').read_text(encoding='utf-8').splitlines()]
    packet=[dict(id='A'+r['id'][1:],text=r['text']) for r in src]+[dict(id=r['review_id'],text=r['text']) for r in win]
    rng.shuffle(packet)
    write(LOCAL/'model1_labels_blind.jsonl',packet)
    (HERE/'control_pool_summary.json').write_text(json.dumps(dict(n_candidates=len(pool),eligible={k:len(v) for k,v in sets.items()},
        historical_provisional_labels=dict(by_author=dist('author'),by_topic=dist('topic')),preservation=len(corpus),
        annotation=len(packet)),indent=2),encoding='utf-8')

if __name__=='__main__':
    run()
