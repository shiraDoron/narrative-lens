import json
from repair import load_repaired,HERE
d=json.loads((HERE/'direct20_source_map.json').read_text())
r={r['id']:r for r in load_repaired()[0]}
for k,v in sorted(d.items()):print(k,r[v]['author'],r[v]['label'])
