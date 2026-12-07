"""Generate three independently seeded Style Rewrite candidates per historical Train source."""
import argparse
import csv
import importlib.util
import json
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_guard_audit_20261129'))
from audit_guards import STUDY, score

MODEL='Qwen/Qwen2.5-0.5B-Instruct'
REVISION='7ae557604adf67be50417f59c2c2f167def9a775'
SEEDS=(7,42,123)
PROMPT=('Rewrite the passage in clear, concise English. Change sentence structure and phrasing. '
        'Preserve every claim, attribution, causal relationship, qualification, and the writer\'s '
        'position and emphasis. Do not add contextual facts. Output only the rewritten passage.')


def run(originals, output):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(min(4,torch.get_num_threads()))
    tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,token=False)
    model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,token=False,
                                              use_safetensors=True,dtype=torch.float32).eval()
    generation=perf_counter()
    generated=[]
    for i,(source,text) in enumerate(originals.items()):
        messages=[dict(role='system',content=PROMPT),dict(role='user',content=text)]
        prompt=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
        inputs=tokenizer(prompt,return_tensors='pt')
        for seed in SEEDS:
            torch.manual_seed(seed)
            with torch.inference_mode():
                tokens=model.generate(**inputs,do_sample=True,temperature=.65,top_p=.9,max_new_tokens=144)
            new=tokens[0,inputs.input_ids.shape[1]:]
            generated.append(dict(row_id=f'{i}/{seed}',source_id=source,condition='local_style',
                                  original=text,rewrite=tokenizer.decode(new,skip_special_tokens=True).strip(),
                                  truncated=len(new)>=144,generated_tokens=len(new),seed=seed))
        print(f'Generated three candidates for source {i+1}/{len(originals)}',flush=True)
    gen_seconds=perf_counter()-generation
    del model
    (output/'style_candidates.json').write_text(json.dumps(dict(model=MODEL,revision=REVISION,prompt=PROMPT,
         seeds=SEEDS,temperature=.65,top_p=.9,generation_seconds=gen_seconds,rows=generated),
         indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    started=perf_counter()
    scored=score(generated)
    spec=importlib.util.spec_from_file_location('frozen_study',STUDY)
    study=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    results=[]
    for row,screen in zip(generated,scored):
        m=study.style_metrics(row['original'],row['rewrite'])
        results.append(dict(**row,passed=screen['passed']=='True',
                            nli=min(float(screen['entailment_forward']),float(screen['entailment_reverse'])),
                            changed=m['substantial_style_change'],reasons=screen['rejection_reasons']))
    decisions=[]
    for source in originals:
        candidates=[c for c in results if c['source_id']==source]
        valid=[r for r in candidates if r['passed'] and r['changed']]
        chosen=max(valid,key=lambda r:r['nli']) if valid else None
        decisions.append(dict(source_id=source,first=candidates[0]['row_id'],
                              selected=chosen['row_id'] if chosen else None,
                              fallback='Original' if not chosen else None))
    payload=dict(generation_seconds=gen_seconds,scoring_seconds=perf_counter()-started,
                 candidate_n=len(results),rejected=sum(not r['passed'] for r in results),
                 unique_per_source=mean(len({r['rewrite'] for r in results if r['source_id']==s}) for s in originals),
                 first_joint=sum(r['passed'] and r['changed'] for r in results if r['seed']==SEEDS[0]),
                 selected_joint=sum(r['selected'] is not None for r in decisions),
                 decisions=decisions,results=results,
                 bias_note='Joint score is a selection criterion and therefore optimistic for external quality.')
    (output/'style_candidate_results.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',
                                                      encoding='utf-8')
    return results, decisions


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--merge-run',type=Path)
    parser.add_argument('--selection',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.merge_run or args.selection:
        if not all((args.merge_run,args.selection,args.output)):
            parser.error('For Train200 specify --merge-run, --selection and a fresh --output')
        from prepare_main import BANK, plan, rows
        approved=plan(args.merge_run,args.selection)
        bank={row['ID']:row for row in rows(BANK)}
        originals={i:bank[i]['Original'] for i in approved['labels']}
        args.output.mkdir(parents=True,exist_ok=False)
        candidates,decisions=run(originals,args.output)
        by_id={row['row_id']:row for row in candidates}
        fields=('ID','source_sha256','single','selected','single_human_qc','selected_human_qc','reviewer_id')
        with (args.output/'REWRITE_QC_TO_FILL.csv').open('x',encoding='utf-8-sig',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader()
            for r in decisions:
                source=r['source_id']
                first=by_id[r['first']]
                writer.writerow(dict(ID=source,source_sha256=bank[source]['source_sha256'],
                    single=first['rewrite'] if not first['truncated'] else '',
                    selected=by_id[r['selected']]['rewrite'] if r['selected'] else ''))
        return
    pilot=json.loads((HERE.parent/'narrative_guard_audit_20261129/train8_pilot.json').read_text(
        encoding='utf-8'))['rows']
    originals={r['row_id'].rsplit('/',1)[0]:r['original'] for r in pilot if r['condition']=='Original'}
    if len(originals)!=8:
        raise ValueError('Expected the eight historical Train pilot sources')
    run(originals,args.output or HERE)


if __name__=='__main__':
    main()
