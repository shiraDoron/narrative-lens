"""Single-span counterfactual probes selected for diagnostic analysis, not deployment."""
import json
from noise import HERE,OLD,SEEDS,load,model
from deep import outcome

# Phrases are keyed by source ID and only accepted on a unique match.
PROBES={
 'creators:424152':('Their crime?', 'Their supposed crime?', 'sarcasm_explicit'),
 'creators:416802':('It goes on like that, accusing Democrats','The agreement goes on accusing Democrats','attribution_explicit'),
 'creators:415836':('Major kudos to Defense Secretary Pete Hegseth.', 'The author strongly commends Defense Secretary Pete Hegseth.', 'stance_explicit'),
 'creators:420217':('Yes. If their victories become a trend, it could sabotage the Democratic Party.',
                    'Yes, the author is worried. If their victories become a trend, it could sabotage the Democratic Party.', 'referent_explicit'),
 'creators:05b33803909c':('Wondering how you\'d feel about this if you were around to see it.',
                    'The author wonders how Lindsey would feel if he were alive to see this.', 'correct_control_referent'),
}

def run():
    rows,_=load()
    train=[r for r in rows if r['split']=='train']
    dev={r['id']:r for r in rows if r['split']=='val'}
    clf=model('text',SEEDS[0]).fit([r['text']['Original'] for r in train],[r['label'] for r in train])
    results=[]
    for rid,(a,b,cue) in PROBES.items():
        r=dev[rid]
        source=r['text']['Original']
        assert source.count(a)==1
        edit=source.replace(a,b,1)
        before=outcome(clf,source)
        after=outcome(clf,edit)
        results.append(dict(id=rid,cue=cue,baseline=before[0],edited=after[0],
            baseline_p_right=before[1],edited_p_right=after[1],truth=r['label']))
    (HERE/'local'/'deep'/'manual_probes.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(results))

if __name__=='__main__':
    run()
