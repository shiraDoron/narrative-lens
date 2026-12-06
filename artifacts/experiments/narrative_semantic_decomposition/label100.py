"""Local blind AI suggestions with a source sentence and a facet code."""
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,subprocess,sys
from pathlib import Path
from time import sleep

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'narrative_aware_noise'))
from noise import OLD
sys.path.insert(0,str(OLD.parent/'fixed_template_20261130'))
from llama_extract import FILE,LOCAL,REPO,REV,RUNTIME,WEIGHT_SHA,request

SYSTEM="""Judge only the excerpt's author's dominant political framing, never guess by name or party. L=clear left/progressive value such as equal rights or collective/public protection. R=clear right/conservative value such as tradition, limited government, markets, or order. A=mixed frames or ideologically ambiguous stance. U=no evidence of author's own political frame, including quotes or mere reportage. Provide the 1-based sentence number with evidence and facet V=value, R=responsibility, S=state role, C=causal account, L=legitimacy, N=no support. Output code:sentence:facet. For A/U use 0:N."""
GRAMMAR='root ::= [LR] ":" [1-9] [0-9]? ":" [VRSCL] | [AU] ":0:N"'

def assess(r):
    items=' '.join(f'{i}. {s}' for i,s in enumerate(r['sentences'],1))
    p=f'<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{items}<|im_end|>\n<|im_start|>assistant\n'
    reply=request('/completion',dict(prompt=p,temperature=0,seed=2041,n_predict=12,grammar=GRAMMAR,
        stop=['<|im_end|>']),timeout=180)['content'].strip()
    label,index,facet=reply.split(':')
    i=int(index)
    valid=i<=len(r['sentences'])
    return dict(id=r['id'],label=label if valid else 'U',index=i if valid else 0,facet=facet if valid else 'N',
                evidence=r['sentences'][i-1] if valid and i else None)

def run():
    work=HERE/'local'
    rows=[json.loads(x) for x in (work/'external100_blind.jsonl').read_text(encoding='utf-8').splitlines()]
    if not LOCAL.exists():
        from huggingface_hub import hf_hub_download
        weights=Path(hf_hub_download(REPO,FILE,revision=REV,local_files_only=True,token=False))
    else:
        weights=LOCAL
    with weights.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==WEIGHT_SHA
    output=work/'external100_suggestions.jsonl'
    done=set()
    if output.exists():
        done={json.loads(l)['id'] for l in output.read_text(encoding='utf-8').splitlines()}
    with (work/'external100_llama.log').open('w') as log:
        proc=subprocess.Popen([str(RUNTIME),'-m',str(weights),'--host','127.0.0.1','--port','18097','-t','6',
            '-np','3','-c','2304','--no-webui'],stdout=log,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        try:
            for _ in range(60):
                if proc.poll() is not None:
                    raise RuntimeError('Local evaluator exited')
                try:
                    if request('/health',timeout=1).get('status')=='ok':
                        break
                except OSError:
                    sleep(1)
            else:
                raise RuntimeError('Local evaluator unavailable')
            with ThreadPoolExecutor(max_workers=3) as pool,output.open('a',encoding='utf-8') as f:
                for result in pool.map(assess,[r for r in rows if r['id'] not in done]):
                    f.write(json.dumps(result,ensure_ascii=False)+'\n')
                    f.flush()
        finally:
            proc.terminate()
            proc.wait(timeout=20)

if __name__=='__main__':
    run()
