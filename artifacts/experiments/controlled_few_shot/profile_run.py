"""Train-only profile, grouped ablation and held-author permutation."""
import json,re,sys
from collections import Counter
from pathlib import Path
import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'fixed_template_repair_20261130'
sys.path.insert(0,str(OLD))
from repair import load_repaired
from run import model
from evaluate_targets import WORD, AUTHOR_PHRASE
import spacy

PILOT=('D01','D02','D03','D04','D06','D09','D12','D15')
CONNECT=set('because although since while when however therefore thus consequently if unless whereas so'.split())
ATTR=re.compile(r"\b(?:the author|according to|says?|said|argues?|claims?|describes?|notes?)\b",re.I)
GROUPS={
 'sentence_length':('sentence_mean','sentence_sd'),'text_length':('words',),
 'sentence_count':('sentences',),'lexical_diversity':('mattr20','word_chars'),
 'function_words':('function_rate','article_rate','pronoun_rate','aux_rate','prep_rate'),
 'connectives':('connective_rate',),'punctuation':('comma','semicolon','colon','question','bang','quotes'),
 'syntax':('subordinate','coordination','dependency_span'),'pos':('noun','verb','adj','adv'),
 'complexity':('long_words','tree_depth'),'attribution':('attribution','author_phrase'),
 'repeated_sequences':('repeated',)
}
TARGET=('sentence_mean','sentence_sd','subordinate','mattr20','word_chars','comma','colon','function_rate','author_phrase')
STRUCT=('words','sentences','sentence_mean','sentence_sd','paragraphs')
CONTROL=('noun','verb','adj','adv','dependency_span','tree_depth','long_words','question','bang','quotes')
NLP=None

def load():
    train,_=load_repaired()
    old={r['source_id']:r['rewrite'] for r in map(json.loads,(OLD/'fs96_rewrites.jsonl').read_text(encoding='utf-8').splitlines())}
    ids=json.loads((OLD/'direct20_source_map.json').read_text())
    key={ids[p]:p for p in PILOT}
    for r in train:
        r['text']['FewShot']=old[r['id']]
        r['pid']=key.get(r['id'])
    return train

def repeated(texts):
    c=Counter()
    for text in texts:
        w=[x.group().casefold() for x in WORD.finditer(text)]
        c.update({tuple(w[i:i+3]) for i in range(len(w)-2)})
    return {k for k,v in c.items() if v>=max(3,len(texts)//5)}

def analyze(texts,spans):
    global NLP
    if NLP is None:
        import torch
        torch.set_num_threads(2)
        NLP=spacy.load('en_core_web_trf',exclude=['ner'])
    output={}
    for text,doc in zip(texts,NLP.pipe(texts,batch_size=8)):
        tokens=[t for t in doc if t.is_alpha or t.like_num]
        n=max(1,len(tokens))
        rate=lambda v:100*v/n
        w=[t.lower_ for t in tokens]
        lens=[sum(t.is_alpha or t.like_num for t in s) for s in doc.sents]
        lens=[x for x in lens if x] or [0]
        windows=[w[i:i+20] for i in range(max(1,len(w)-19))]
        dep=Counter(t.dep_ for t in tokens)
        pos=Counter(t.pos_ for t in tokens)
        output[text]=dict(words=len(w),sentences=len(lens),sentence_mean=float(np.mean(lens)),sentence_sd=float(np.std(lens)),
           mattr20=float(np.mean([len(set(x))/max(1,len(x)) for x in windows])),word_chars=float(np.mean([len(t) for t in w])) if w else 0,
           function_rate=rate(sum(pos[k] for k in ('DET','PRON','AUX','ADP','CCONJ','SCONJ','PART'))),
           article_rate=rate(sum(w.count(k) for k in ('a','an','the'))),pronoun_rate=rate(pos['PRON']),
           aux_rate=rate(pos['AUX']),prep_rate=rate(pos['ADP']),connective_rate=rate(sum(k in CONNECT for k in w)),
           comma=rate(text.count(',')),semicolon=rate(text.count(';')),colon=rate(text.count(':')),question=rate(text.count('?')),
           bang=rate(text.count('!')),quotes=rate(sum(text.count(q) for q in '"“”')),
           subordinate=rate(sum(dep[k] for k in ('advcl','ccomp','xcomp','relcl','acl'))),coordination=rate(dep['conj']),
           dependency_span=float(np.mean([abs(t.head.i-t.i) for t in tokens])) if tokens else 0,
           noun=rate(pos['NOUN']+pos['PROPN']),verb=rate(pos['VERB']),adj=rate(pos['ADJ']),adv=rate(pos['ADV']),
           long_words=rate(sum(len(k)>=8 for k in w)),tree_depth=float(np.mean([sum(1 for _ in t.ancestors) for t in tokens])) if tokens else 0,
           attribution=rate(len(ATTR.findall(text))),author_phrase=len(AUTHOR_PHRASE.findall(text)),
           repeated=rate(sum(tuple(w[i:i+3]) in spans for i in range(len(w)-2))),paragraphs=len(re.split(r'\n\s*\n',text)))
    return output

def diagnose(train,features):
    labels=[r['label'] for r in train]
    authors=[r['author'] for r in train]
    splits=list(StratifiedGroupKFold(3,shuffle=True,random_state=42).split(train,labels,authors))
    assert all(not {authors[i] for i in a}&{authors[i] for i in b} for a,b in splits)
    y=np.array(labels)
    keys=[k for g in GROUPS.values() for k in g]
    score=lambda p:f1_score(y,p,average='macro')
    results={}
    for arm in ('Original','FewShot'):
        X=np.array([[features[r['text'][arm]][k] for k in keys] for r in train])
        baseline=np.empty(len(y),dtype=y.dtype)
        ablated={g:baseline.copy() for g in GROUPS}
        permuted={g:[baseline.copy() for _ in range(20)] for g in GROUPS}
        random=np.random.default_rng(61)
        for a,b in splits:
            clf=model('style',42).fit(X[a],y[a])
            baseline[b]=clf.predict(X[b])
            orders=[random.permutation(len(b)) for _ in range(20)]
            for g,ks in GROUPS.items():
                indices=[keys.index(k) for k in ks]
                keep=[i for i in range(len(keys)) if i not in indices]
                ablated[g][b]=model('style',42).fit(X[a][:,keep],y[a]).predict(X[b][:,keep])
                for i,order in enumerate(orders):
                    sample=X[b].copy()
                    sample[:,indices]=sample[order][:,indices]
                    permuted[g][i][b]=clf.predict(sample)
        base=score(baseline)
        results[arm]=dict(full=base,groups={g:dict(ablated=score(ablated[g]),
            permutation_drop=float(np.mean([base-score(p) for p in permuted[g]]))) for g in GROUPS})
    return results

if __name__=='__main__':
    train=load()
    ref=[r['text']['FewShot'] for r in train if not r['pid']]
    spans=repeated(ref)
    texts=list(dict.fromkeys(r['text'][a] for r in train for a in ('Original','FewShot')))
    feat=analyze(texts,spans)
    profile={k:[float(x) for x in np.quantile([feat[t][k] for t in ref],[.15,.85])] for k in TARGET}
    profile['author_phrase']=[0,int(np.ceil(profile['author_phrase'][1]))]
    profile['paragraphs']=[1,1]
    (HERE/'profile.json').write_text(json.dumps(dict(n=len(ref),quantiles=[.15,.85],bounds=profile,spans=sorted(spans),parser=NLP.meta['version']),indent=2),encoding='utf-8')
    (HERE/'baseline_features.json').write_text(json.dumps(feat,ensure_ascii=False),encoding='utf-8')
    (HERE/'importance.json').write_text(json.dumps(diagnose(train,feat),indent=2),encoding='utf-8')
