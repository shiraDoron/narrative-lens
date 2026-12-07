"""Run a CPU round-trip translation smoke on synthetic anchor controls."""
import json
import platform
import re
import time
from pathlib import Path

import torch
import transformers
from transformers import MarianMTModel, MarianTokenizer

HERE = Path(__file__).resolve().parent
MODELS = [
    ('Helsinki-NLP/opus-mt-en-fr', 'dd7f6540a7a48a7f4db59e5c0b9c42c8eea67f18', False),
    ('Helsinki-NLP/opus-mt-fr-en', 'c4aed37b318c763fd177aa449b44e3b783cc6c02', True),
]
CASES = [
    ('attribution', ['According to Dr. Mira Lane, the board may delay the decision.',
                     'That possibility matters because the next meeting is soon.'], 'According to Dr. Mira Lane'),
    ('negation', ['The committee did not endorse the revised proposal.',
                  'The discussion lasted longer than expected.'], 'did not endorse'),
    ('quotation', ['The chair said, "We will review the appeal next week."',
                   'The announcement closed a lengthy public meeting.'], 'We will review the appeal next week.'),
    ('numbers', ['The report records 17 approvals and 4 rejections.',
                 'The figures will be discussed at the next public meeting.'], '17 approvals and 4 rejections'),
]


def translate(texts, spec):
    repo, rev, safetensors = spec
    tokenizer = MarianTokenizer.from_pretrained(repo, revision=rev, token=False)
    model = MarianMTModel.from_pretrained(repo, revision=rev, token=False,
                                          use_safetensors=safetensors, weights_only=True)
    model.eval()
    inputs = tokenizer(texts, return_tensors='pt', padding=True)
    with torch.inference_mode():
        output = model.generate(**inputs, num_beams=4, max_new_tokens=96, do_sample=False)
    if int(output.shape[1]) >= 97:
        raise ValueError('A smoke output may have been truncated')
    return tokenizer.batch_decode(output, skip_special_tokens=True)


def contains(text, anchor):
    return re.sub(r'\s+', ' ', anchor.casefold()) in re.sub(r'\s+', ' ', text.casefold())


def run():
    torch.set_num_threads(min(4, torch.get_num_threads()))
    texts = [sentence for _, sentences, _ in CASES for sentence in sentences]
    started = time.monotonic()
    translations = translate(translate(texts, MODELS[0]), MODELS[1])
    records = []
    for i, (case, sentences, anchor) in enumerate(CASES):
        regenerated = translations[2*i:2*i+2]
        variants = {'unconstrained': regenerated, 'locked_first_sentence': [sentences[0], regenerated[1]]}
        results = {k: {'text': ' '.join(v), 'exact_anchor_retained': contains(' '.join(v), anchor),
                       'changed_sentence_count': sum(a != b for a, b in zip(sentences, v))}
                   for k, v in variants.items()}
        records.append({'case': case, 'original': ' '.join(sentences),
                        'anchor': anchor, 'arms': results})
    output = dict(models=[{'repo': repo, 'revision': rev} for repo, rev, _ in MODELS], device='cpu',
                  python=platform.python_version(), torch=torch.__version__, transformers=transformers.__version__,
                  generation={'num_beams': 4, 'max_new_tokens': 96, 'do_sample': False}, cases=records)
    (HERE / 'BACKTRANSLATION_SMOKE.json').write_text(
        json.dumps(output, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(f'Completed four synthetic source pairs in {time.monotonic()-started:.1f} seconds.')


if __name__ == '__main__':
    run()
