"""Render figures and extract diagnostic pairs without refitting an estimator."""
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from run import ARMS, HERE, load, load_features

RUN=HERE/'run01'


def main():
    items,_=load()
    train=[r for r in items if r['split']=='train']
    result=json.loads((RUN/'results.json').read_text(encoding='utf-8'))
    full=result['train_loao']['all']
    feature,_=load_features()
    raw=np.array([feature(r['text']['Original']) for r in train])
    mean,sd=raw.mean(0),raw.std(0)
    sd[sd==0]=1
    diagnostic=[]
    for r,source in zip(train,raw):
        variant=np.array(feature(r['text']['Uniform']))
        before=float(np.sqrt(np.mean(((source-mean)/sd)**2)))
        after=float(np.sqrt(np.mean(((variant-mean)/sd)**2)))
        qc=r['qc']['Uniform']
        diagnostic.append(dict(source_id=r['id'],author=r['author'],distance_before=before,
            distance_after=after,convergence_delta=before-after,automatic_pass=qc['passed']=='True',
            flags=qc['rejection_reasons'],original=r['text']['Original'],rewrite=r['text']['Uniform']))
    flagged=sorted([r for r in diagnostic if not r['automatic_pass']],key=lambda r:-r['convergence_delta'])
    accepted=sorted([r for r in diagnostic if r['automatic_pass']],key=lambda r:r['convergence_delta'])
    enriched=dict(n=len(train),closest_flagged=flagged[:3],diverging_passed=accepted[:3],
        author_class_balance={a:dict(Counter(r['label'] for r in train if r['author']==a))
                              for a in sorted({r['author'] for r in train})})
    (RUN/'diagnostic_pairs.json').write_text(json.dumps(enriched,indent=2,ensure_ascii=False)+'\n',
                                              encoding='utf-8')

    fig,axes=plt.subplots(1,2,figsize=(11,4.2),layout='constrained')
    labels=('Original','Paraphrase','Style Rewrite','Uniform')
    x=np.arange(len(ARMS))
    conv=full['convergence']
    axes[0].bar(x-.18,[conv[a]['between_author'] for a in ARMS],.36,label='Between authors',color='#216869')
    axes[0].bar(x+.18,[conv[a]['within_author'] for a in ARMS],.36,label='Within author',color='#b86b45')
    axes[0].set(xticks=x,xticklabels=labels,ylabel='Variance (Original-based scaling)',title='Surface style dispersion')
    axes[0].tick_params(axis='x',labelrotation=16)
    axes[0].legend(frameon=False)
    m=full['text']['metrics']
    grid=np.array([[m[f'{a}/{b}']['macro_f1_mean'] for b in ARMS] for a in ARMS])
    image=axes[1].imshow(grid,vmin=0,vmax=.6,cmap='Blues')
    for i,j in np.ndindex(grid.shape):
        axes[1].text(j,i,f'{grid[i,j]:.3f}',ha='center',va='center')
    axes[1].set(xticks=x,yticks=x,xticklabels=labels,yticklabels=labels,
                xlabel='Assessment text',ylabel='Fit text',title='Held-author narrative Macro-F1')
    axes[1].tick_params(axis='x',labelrotation=16)
    fig.colorbar(image,ax=axes[1],shrink=.82)
    fig.suptitle('Four paired arms on 96 historical Train sources')
    fig.savefig(RUN/'results.png',dpi=170)
    plt.close(fig)


if __name__=='__main__':
    main()
