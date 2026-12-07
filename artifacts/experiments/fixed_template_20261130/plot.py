"""Render paired style, author-identification and narrative diagnostics."""
import argparse
import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def run(path,qc_path):
    result=json.loads((path/'results.json').read_text(encoding='utf-8'))
    qc=json.loads(qc_path.read_text(encoding='utf-8'))['summary']
    train=result['train']['all']
    arms=('Original','Paraphrase','Style','Uniform','Soft','Strict','Ultra')
    x=np.arange(len(arms))
    fig,axs=plt.subplots(2,2,figsize=(12,7.5),layout='constrained')
    ax=axs[0,0]
    ax.bar(x-.18,[train['convergence'][a]['between'] for a in arms],.36,label='Between authors',color='#245662')
    ax.bar(x+.18,[train['convergence'][a]['within'] for a in arms],.36,label='Within authors',color='#b56844')
    ax.set_title('Style dispersion on original scale')
    ax.legend(frameon=False)
    ax=axs[0,1]
    author=[mean(r['macro_f1'] for r in train['author'][f'{a}/{a}']) for a in arms]
    ax.bar(x,author,color='#245662')
    ax.axhline(1/9,color='#666666',linestyle=':',label='Uniform chance reference')
    ax.set_title('Author probe after refitting (Macro-F1)')
    ax.legend(frameon=False)
    ax=axs[1,0]
    for kind,fmt in [('text','o-'),('style','s--')]:
        ax.plot(x,[train[kind]['metrics'][f'{a}/{a}']['macro_f1_mean'] for a in arms],fmt,label=kind)
    ax.set_title('Held-author narrative Macro-F1')
    ax.legend(frameon=False)
    ax=axs[1,1]
    fixed=arms[-3:]
    ax.bar(np.arange(3)-.18,[qc[a]['nli']/qc[a]['n'] for a in fixed],.36,label='NLI',color='#3a756d')
    ax.bar(np.arange(3)+.18,[qc[a]['full']/qc[a]['n'] for a in fixed],.36,label='Full QC',color='#9c4f37')
    ax.set(xticks=np.arange(3),xticklabels=fixed,ylim=(0,1),title='Preservation screen on 18 sources')
    ax.legend(frameon=False)
    for ax in list(axs.flat)[:3]:
        ax.set(xticks=x,xticklabels=arms)
        ax.tick_params(axis='x',labelrotation=18)
    fig.suptitle('Fixed Template Style Normalization: matched Train analysis')
    fig.savefig(path/'figure.png',dpi=170)
    plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    parser.add_argument('qc',type=Path)
    a=parser.parse_args()
    run(a.run,a.qc)
