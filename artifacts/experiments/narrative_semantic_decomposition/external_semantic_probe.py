"""Apply the historical semantic pipeline to three supplementary provisional rows."""
import csv,json
import spacy,torch
from semantic import HERE,OLD,SEEDS,load,model,scores
from semantic_decomposition import analyze_text,serialize

def run():
    torch.set_num_threads(2)
    work=HERE/'local'
    with (work/'supplementary_review.tsv').open(encoding='utf-8-sig',newline='') as f:
        y={i:'Left-wing' if lab=='L' else 'Right-wing' for i,lab,_,_ in csv.reader(f,delimiter='\t') if lab in ('L','R')}
    rows=[r for r in map(json.loads,(work/'supplementary_blind.jsonl').read_text(encoding='utf-8').splitlines()) if r['review_id'] in y]
    nlp=spacy.load('en_core_web_trf',exclude=['ner'])
    reps={r['text']:r['representation'] for r in map(json.loads,(work/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
    train=[r for r in load()[0] if r['split']=='train']
    for r in rows:
        reps[r['text']]=analyze_text(r['text'],nlp)
    out={}
    for combo in (False,True):
        name='original_plus_semantic' if combo else 'semantic_only'
        encode=lambda text:(text+' ' if combo else '')+serialize(reps[text])
        clf=model('text',SEEDS[0]).fit([encode(r['text']['Original']) for r in train],[r['label'] for r in train])
        out[name]=scores([y[r['review_id']] for r in rows],clf.predict([encode(r['text']) for r in rows]))
    (HERE/'external_semantic_probe.json').write_text(json.dumps(dict(human_verified=0,results=out),indent=2),encoding='utf-8')

if __name__=='__main__':
    run()
