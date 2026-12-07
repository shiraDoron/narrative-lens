"""Audit Train candidate identities, balance, and captured source provenance."""
from collections import Counter
import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'src'))
from narrative_lens.data.text_dedup import NEAR_DUP_THRESHOLD, get_shingles, jaccard

COLLECTION=HERE.parent/'train_collection_v2_20261117'
BANK=COLLECTION/'CANDIDATES.csv'
QUARANTINE=COLLECTION/'QUARANTINED_SOURCES.csv'


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def run():
    rows=read(BANK)
    if {r['split'] for r in rows}!={'train'}:
        raise ValueError('Expected Train-only inputs')
    if any(r['human_label'].strip() for r in rows):
        raise ValueError('Use the immutable pre-review baseline bank')
    author_counts=Counter(r['author'] for r in rows)
    priority_counts=Counter(r['author'] for r in rows if r['priority_political_review']=='True')
    urls=Counter(r['source_url'] for r in rows)
    hashes=Counter(r['source_sha256'] for r in rows)
    body_hashes=Counter(r['body_sha256'] for r in rows)
    article_groups=Counter(r['article_group'] for r in rows)
    shards=[get_shingles(r['Original']) for r in rows]
    pairs=[(rows[i]['ID'],rows[j]['ID']) for i,j in combinations(range(len(rows)),2)
           if jaccard(shards[i],shards[j])>=NEAR_DUP_THRESHOLD]
    snapshots={}
    missing=[]
    mismatch=[]
    for r in rows:
        p=ROOT/r['source_snapshot']
        if p not in snapshots and p.is_file():
            snapshots[p]=sha256(p.read_bytes()).hexdigest()
        if p not in snapshots:
            missing.append(r['ID'])
        elif snapshots[p]!=r['snapshot_sha256']:
            mismatch.append(r['ID'])
    out=dict(n=len(rows), author_counts=dict(sorted(author_counts.items())),
             priority_counts=dict(sorted(priority_counts.items())), human_label_counts={},
             excerpt_words=dict(min=min(int(r['word_count']) for r in rows),
                                median=median(int(r['word_count']) for r in rows),
                                max=max(int(r['word_count']) for r in rows)),
             missing_provenance_ids=[r['ID'] for r in rows if any(not r[k].strip() for k in
                                     ('title','byline','source_snapshot','retrieved_at_utc'))],
             markup_fragment_ids=[r['ID'] for r in rows
                                  if re.search(r'</?[a-zA-Z][^>]*>|&(?:nbsp|amp);|\ufffd',r['Original'])],
             exact_duplicate_urls=sum(n-1 for n in urls.values() if n>1),
             exact_duplicate_article_groups=sum(n-1 for n in article_groups.values() if n>1),
             exact_duplicate_excerpt_sha256=sum(n-1 for n in hashes.values() if n>1),
             exact_duplicate_body_sha256=sum(n-1 for n in body_hashes.values() if n>1),
             lexical_near_duplicate_pairs=pairs,
             lexical_near_duplicate_threshold=NEAR_DUP_THRESHOLD,
             quarantined_overlap=sorted(set(urls)&{r['source_url'] for r in read(QUARANTINE)}),
             source_domains=dict(sorted(Counter(r['source_url'].split('/')[2] for r in rows).items())),
             missing_snapshot_ids=missing, mismatched_snapshot_ids=mismatch,
             input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (BANK,QUARANTINE)})
    (HERE/'candidate_audit.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
