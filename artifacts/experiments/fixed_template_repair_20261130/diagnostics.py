import json
from collections import Counter
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from repair import ARMS, HERE, load_repaired

number=re.compile(r'\b\d+(?:[.,]\d+)*\b')


def run():
    results=json.loads((HERE/'results.json').read_text())
    train,_=load_repaired()
    examples=[]
    counts={a:Counter() for a in ARMS}
    for row in train:
        src=set(number.findall(row['text']['Original']))
        fields=set(number.findall(' '.join(v for v in row['slots'].values() if v)))
        for arm in ARMS:
            output=set(number.findall(row['text'][arm]))
            counts[arm].update(loss=bool(src-output),addition=bool(output-src),
                missing_before_render=bool(src-fields),lost_at_render=bool((src&fields)-output))
            if arm=='Soft' and (src-output or output-src) and len(examples)<12:
                examples.append(dict(id=row['id'],source=sorted(src),extracted=sorted(fields),soft=sorted(output)))
    with (HERE/'numeric_trace.json').open('w',encoding='utf-8') as f:
        json.dump(dict(counts=counts,examples=examples),f,indent=2)
    fig,axes=plt.subplots(1,2,figsize=(10,4.2),layout='constrained')
    names=['Original','Uniform','Soft','Strict','Soft revised','Iterative','Claim list']
    colors=['#68778c','#68778c','#4661a8','#4661a8','#b15434','#3b8278','#3b8278']
    for ax,metric,title in zip(axes,['text','structure'],['Lexical classifier','Structure only']):
        values=[results[metric]['metrics'][f'{a}/{a}']['macro_f1_mean'] for a in ARMS]
        ax.barh(names,values,color=colors)
        ax.invert_yaxis()
        ax.set(xlim=(0,.7),title=title,xlabel='Macro-F1 (Train, held-out author)')
        ax.bar_label(ax.containers[0],fmt='%.3f',padding=3,fontsize=8)
        ax.spines[['top','right']].set_visible(False)
    fig.savefig(HERE/'train_comparison.png',dpi=170)


if __name__=='__main__':
    run()
