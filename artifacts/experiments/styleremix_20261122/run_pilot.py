"""Prepare the historical Train inputs or run the pinned official StyleRemix quickstart."""

import argparse
import csv
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
MINIMAL = HERE.parent / 'minimal_followup_20261117'
UPSTREAM_COMMIT = 'c999002c4a5e858ac452794b20b896d06137a13c'
UPSTREAM_URL = 'https://github.com/jfisher52/StyleRemix'
TRAIN_EXPORT_SHA256 = '2c3bdcfc4fbe296d0e0770dd622c3baadd97a63c6c3dcdec64d84394a36c805b'
GIB = 1024**3
SEED = 42
# A fixed manual-slider pilot. The two directions were used in the pre-output smoke attempt.
SLIDERS = dict(length=0, function_words=.7, grade_level=-.7, formality=0,
               sarcasm=0, voice=0, persuasive=0, descriptive=0, narrative=0, expository=0)
SMOKE_TEXT = 'Hey, how are you doing'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def export_inputs(path):
    summary = read_json(HERE / 'summary.json')
    source = MINIMAL / 'generated_rewrites.jsonl'
    cohort = MINIMAL / 'analysis_cohort.csv'
    for file in (source, cohort):
        key = file.relative_to(HERE.parents[2]).as_posix()
        if digest(file) != summary['input_sha256'][key]:
            raise ValueError(f'Historical Train input differs from the comparison snapshot: {file}')
    with cohort.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 9 or {r['split'] for r in rows} != {'train'}:
        raise ValueError('Expected nine historical Train rows')
    originals = {r['row_id']: r for r in read_jsonl(source) if r['condition'] == 'Original'}
    if set(originals) != {r['row_id'] for r in rows}:
        raise ValueError('Original and cohort IDs differ')
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        for row in rows:
            original = originals[row['row_id']]
            if original['original'] != original['rewrite']:
                raise ValueError('An Original differs from its source field')
            stream.write(json.dumps(dict(row_id=row['row_id'], split='train',
                                         original=original['original']), ensure_ascii=False) + '\n')
    signature = digest(path)
    if signature != TRAIN_EXPORT_SHA256:
        raise ValueError(f'Export differs from the frozen nine-text payload: {signature}')
    print(f'Exported nine originals. SHA-256: {signature}')


def check_access(checkpoints):
    from huggingface_hub import get_token, hf_hub_download

    if not get_token():
        raise SystemExit('Hugging Face token missing. Obtain gated access and set HF_TOKEN or run huggingface-cli login.')
    # Force a network check so cached files cannot mask expired access.
    hf_hub_download(checkpoints['base_model'], 'config.json',
                    revision=checkpoints['base_revision'], token=True, force_download=True)
    print('Authorized download of the pinned base config succeeded.', flush=True)


def load_upstream(path):
    rev = subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(path), 'status', '--porcelain', '--untracked-files=no'],
                                    text=True).strip()
    if rev != UPSTREAM_COMMIT or dirty:
        raise ValueError('Use a clean checkout of the pinned official StyleRemix revision')
    spec = importlib.util.spec_from_file_location('official_styleremix_quickstart', path / 'quickstart.py')
    quickstart = importlib.util.module_from_spec(spec)
    # The upstream script sets relative cache variables intended for its own demo.
    # Retain the caller's cache location so the large checkpoints land on the designated disk.
    importlib.import_module('transformers')
    importlib.import_module('peft')
    with patch.dict(os.environ):
        spec.loader.exec_module(quickstart)
    return quickstart


def load_model(checkpoints, upstream):
    from huggingface_hub import constants, hf_hub_download, try_to_load_from_cache
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if list(upstream.MODEL_PATHS.items()) != [(r['axis'], r['model_id']) for r in checkpoints['adapters']]:
        raise ValueError('Checkpoint inventory differs from the official quickstart')
    cache = Path(constants.HF_HUB_CACHE)
    cache.mkdir(parents=True, exist_ok=True)
    base_id, revision = checkpoints['base_model'], checkpoints['base_revision']
    base_files = [(base_id, revision, name, size) for name, size in checkpoints['base_weight_bytes'].items()]
    adapter_files = [(r['model_id'], r['revision'], 'adapter_model.safetensors', r['weight_bytes'])
                     for r in checkpoints['adapters']]
    missing = sum(size for repo, rev, name, size in base_files + adapter_files
                  if not isinstance(try_to_load_from_cache(repo, name, revision=rev), str))
    if shutil.disk_usage(cache).free < missing + 8 * GIB:
        raise SystemExit(f'Insufficient HF cache space at {cache}. Need {missing / GIB + 8:.1f} GiB free.')

    # Same tokenizer, default base dtype, padding resize and adapter load order as upstream.
    tokenizer = AutoTokenizer.from_pretrained(base_id, revision=revision, token=True,
                                              add_bos_token=True, add_eos_token=False, padding_side='left')
    tokenizer.add_special_tokens({'pad_token': '<padding_token>'})
    base = AutoModelForCausalLM.from_pretrained(base_id, revision=revision, token=True,
                                               use_safetensors=True).to('cuda')
    base.resize_token_embeddings(len(tokenizer))
    model = None
    for row in checkpoints['adapters']:
        print(f"Checking and loading {row['axis']}", flush=True)
        repo, rev = row['model_id'], row['revision']
        config = Path(hf_hub_download(repo, 'adapter_config.json', revision=rev))
        weights = Path(hf_hub_download(repo, 'adapter_model.safetensors', revision=rev))
        if (digest(config) != row['config_sha256'] or weights.stat().st_size != row['weight_bytes']
                or digest(weights) != row['weight_sha256']):
            raise ValueError(f'Checkpoint integrity check failed for {repo}@{rev}')
        if model is None:
            model = PeftModel.from_pretrained(base, config.parent, adapter_name=row['axis']).to('cuda')
        else:
            model.load_adapter(config.parent, adapter_name=row['axis'])
    return model.to('cuda').eval(), tokenizer


def generate(rows, checkpoints, upstream, output, *, loader=load_model, variant=None):
    import numpy as np
    import torch

    if not torch.cuda.is_available():
        raise SystemExit('CUDA GPU unavailable. Generation did not start.')
    free, total = torch.cuda.mem_get_info()
    if variant is None and (total < 39 * GIB or free < 37 * GIB):
        raise SystemExit(f'Stock FP32 path requires at least 39 GiB total and 37 GiB free VRAM for this pilot. '
                         f'Detected {total / GIB:.1f} GiB total and {free / GIB:.1f} GiB free.')
    if output.exists():
        raise FileExistsError(f'Use a fresh output directory: {output}')
    check_access(checkpoints)
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    devices = range(torch.cuda.device_count()) if variant else (torch.cuda.current_device(),)
    for device in devices:
        torch.cuda.reset_peak_memory_stats(device)
    model, tokenizer = loader(checkpoints, upstream)
    lengths = [len(tokenizer(upstream.convert_data_to_format(r['original']))['input_ids']) for r in rows]
    if max(lengths) > 2048:
        raise SystemExit('A formatted input exceeds the upstream 2048-token limit. No generation started.')

    output.mkdir(parents=True)
    with (output / 'generated_rewrites.jsonl').open('x', encoding='utf-8', newline='\n') as stream:
        for row, length in zip(rows, lengths):
            token_counts = []
            original_generate = model.generate

            def record_length(*args, **kwargs):
                sequences = original_generate(*args, **kwargs)
                token_counts.append(sequences.shape[-1] - kwargs['input_ids'].shape[-1])
                return sequences

            with patch.object(model, 'generate', side_effect=record_length):
                result = upstream.remix(model, tokenizer, row['original'], **SLIDERS)
            generated_tokens, = token_counts
            record = dict(row_id=row['row_id'], condition='StyleRemix', original=row['original'],
                          rewrite=result['output'], full_output=result['full_output'],
                          input_tokens=length, generated_tokens=generated_tokens, sliders=SLIDERS,
                          truncated=generated_tokens >= upstream.MAX_NEW_TOKENS, human_verified=False)
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')
            stream.flush()
    manifest = dict(upstream_commit=UPSTREAM_COMMIT, upstream_url=UPSTREAM_URL,
                    base_model=checkpoints['base_model'], base_revision=checkpoints['base_revision'],
                    checkpoints_sha256=digest(HERE / 'checkpoints.json'), seed=SEED, sliders=SLIDERS,
                    generation_config=model.generation_config.to_dict(),
                    base_dtype=str(model.get_input_embeddings().weight.dtype),
                    gpu=torch.cuda.get_device_name(), peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
                    peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(), count=len(rows),
                    smoke=len(rows) == 1, python=sys.version,
                    packages={p: importlib.metadata.version(p) for p in
                              ('torch', 'transformers', 'peft', 'accelerate', 'huggingface-hub', 'numpy')},
                    original_inputs_sha256=hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest(),
                    outputs_sha256=digest(output / 'generated_rewrites.jsonl'))
    if variant:
        manifest['variant'] = variant
        manifest['cuda_devices'] = [
            dict(name=torch.cuda.get_device_name(device),
                 peak_allocated_bytes=torch.cuda.max_memory_allocated(device),
                 peak_reserved_bytes=torch.cuda.max_memory_reserved(device))
            for device in devices
        ]
    (output / 'run_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Completed {len(rows)} outputs. Manifest: {output / "run_manifest.json"}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('export').add_argument('destination', type=Path)
    commands.add_parser('check-access')
    for command in ('smoke', 'run'):
        step = commands.add_parser(command)
        step.add_argument('--upstream', type=Path, required=True)
        step.add_argument('--output', type=Path, required=True)
        if command == 'run':
            step.add_argument('--inputs', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'export':
        export_inputs(args.destination)
        return
    checkpoints = read_json(HERE / 'checkpoints.json')
    if args.command == 'check-access':
        check_access(checkpoints)
        return
    rows = [dict(row_id='upstream-smoke', original=SMOKE_TEXT)]
    if args.command == 'run':
        if digest(args.inputs) != TRAIN_EXPORT_SHA256:
            raise ValueError('Input file differs from the local Train export')
        rows = read_jsonl(args.inputs)
        if (len(rows) != 9 or len({r['row_id'] for r in rows}) != 9
                or any(set(r) != {'row_id', 'split', 'original'} or r['split'] != 'train'
                       or not r['original'].strip() for r in rows)):
            raise ValueError('Expected exactly nine unique exported Train Originals')
    generate(rows, checkpoints, load_upstream(args.upstream), args.output)


if __name__ == '__main__':
    main()
