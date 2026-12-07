"""Train-only matched evaluation and blinded review exports."""
import csv
import random
import re

import repair
import evaluate as prior
from extract import FIELDS
from run import load_features, matrix, np


def structure(text):
    sentences=repair.units(text)
    sizes=[len(s.split()) for s in sentences] or [0]
    length=max(1,len(text))
    return [sum(sizes),len(sizes),float(np.mean(sizes)),float(np.std(sizes)),
            len(text.splitlines()),len(re.findall(r'no explicit entry',text,re.I)),
            *[text.count(p)/length for p in ':;,.-!?()']]


def review(held):
    cards=[]
    key={}
    for r in held:
        for arm in repair.ARMS[1:]:
            rid=f"R{len(cards)+1:03}"
            key[rid]=dict(source=r['id'],arm=arm)
            cards.append(dict(review_id=rid,source=r['text']['Original'],candidate=r['text'][arm],
                              claim='',stance='',causality='',responsibility='',legitimacy='',
                              values='',qualifications='',emphasis='',omissions='',additions='',evidence=''))
    for s in (1,2):
        order=cards.copy()
        random.Random(s).shuffle(order)
        with (repair.HERE/f'review_{s}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(cards[0]))
            writer.writeheader()
            writer.writerows(order)
    return key


def run():
    rows,_=repair.load_repaired()
    train=[r for r in rows if r['split']=='train']
    authors=sorted({r['author'] for r in train})
    folds=[([r for r in train if r['author']!=a],[r for r in train if r['author']==a]) for a in authors]
    feature,_=load_features()
    arms=repair.ARMS
    prior.ARMS=arms
    surface={(r['id'],a):feature(r['text'][a]) for r in train for a in arms}
    structures={(r['id'],a):structure(r['text'][a]) for r in train for a in arms}
    missing={(r['id'],'Missing'):[int(r['slots'][f] is None) for f in FIELDS] for r in train}
    _,held=repair.quality_samples(rows)
    review_key=review(held)
    payload=dict(n=len(train),n_authors=len(authors),review_key=review_key,
        text=matrix(folds,arms,surface,'text'),style=matrix(folds,arms,surface,'style'),
        structure=matrix(folds,arms,structures,'style'),
        missing=matrix(folds,('Missing',),missing,'style'),
        author=prior.author_probe(train,surface),convergence=prior.convergence(train,surface),
        coverage={a:sum(r['trace']['source_coverage'][a] for r in train)
                  for a in ('Soft','Strict',*repair.NEW)},
        units=sum(len(r['trace']['claims']) for r in train),
        source_recovery=sum(bool(r['trace']['history'][0]['uncovered_unit_indexes']) for r in train),
        exact_lexical_copy={a:sum(repair.canon(r['text'][a])==repair.canon(r['text']['Original'])
                                  for r in train) for a in arms})
    prior.save_matrix(payload,repair.HERE)


if __name__=='__main__':
    run()
