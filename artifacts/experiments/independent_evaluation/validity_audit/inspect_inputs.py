"""Print the recorded input hashes and keys of the noise results (read-only)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
res = json.loads((ROOT / 'experiments/narrative_aware_noise/local/noise/results.json').read_text(encoding='utf-8'))
print('keys:', list(res))
print(json.dumps(res.get('inputs'), indent=1, ensure_ascii=False)[:2000])
print('corpus_sha256:', res.get('corpus_sha256'))
print('rule_names:', res.get('rule_names'))
