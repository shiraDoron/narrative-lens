"""Train-only held-author sensitivity using the existing frozen production encoder."""
import json
import sys

from run import ARMS, EXP, HERE, load, matrix

sys.path.insert(0,str(EXP/'main_training_runtime_20261110'))
from trainer import load_backend, encode_texts, encoder_identity


def main():
    records,_=load()
    records=[row for row in records if row['split']=='train']
    backend,encoder=load_backend()
    backend.torch.set_num_threads(min(4,backend.torch.get_num_threads()))
    vectors,audit=encode_texts(backend,encoder,[text for row in records for text in row['text'].values()])
    lookup={(r['id'],arm):vectors[text] for r in records for arm,text in r['text'].items()}
    folds=[([r for r in records if r['author']!=a],[r for r in records if r['author']==a])
           for a in sorted({r['author'] for r in records})]
    result=matrix(folds,ARMS,lookup,'embedding')
    result['encoder']=encoder_identity(encoder)
    result['tokenization_audit']=audit
    (HERE/'run01/embedding_sensitivity.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
