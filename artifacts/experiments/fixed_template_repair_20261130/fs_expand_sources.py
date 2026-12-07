from repair import HERE,load_repaired
import json,sys
rows,_=load_repaired()
old=set(json.loads((HERE/'direct20_source_map.json').read_text()).values())
new=sorted((r for r in rows if r['id'] not in old),key=lambda r:r['id'])
assert len(new)==76
for i,r in enumerate(new,1):
 if int(sys.argv[1])<=i<=int(sys.argv[2]):print(f"{i:02} {r['text']['Original']}")
