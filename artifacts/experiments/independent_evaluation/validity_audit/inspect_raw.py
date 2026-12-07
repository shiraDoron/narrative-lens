import json
from pathlib import Path

EXP = Path(__file__).resolve().parents[2]
NN = EXP / 'narrative_aware_noise' / 'local'

dev = json.loads((NN / 'noise' / 'development_predictions.json').read_text(encoding='utf-8'))
print('dev arms:', list(dev))
print('dev row keys:', list(dev['Original'][0]))
print('dev rows per arm:', {k: len(v) for k, v in dev.items()})

audit = json.loads((NN / 'deep' / 'private_development_audit.json').read_text(encoding='utf-8'))
print('audit n:', len(audit))
print('audit keys:', list(audit[0]))
print('audit original keys:', list(audit[0]['original']))

res = json.loads((NN / 'noise' / 'results.json').read_text(encoding='utf-8'))
print('results top keys:', list(res))
print('cohort keys:', list(res['cohort']))
print('dev arms in cohort:', list(res['cohort']['development']))
print('inputs type:', type(res['inputs']).__name__, len(res['inputs']))
print('inputs[0] keys:', list(res['inputs'][0]) if isinstance(res['inputs'], list) else list(res['inputs'])[:5])
