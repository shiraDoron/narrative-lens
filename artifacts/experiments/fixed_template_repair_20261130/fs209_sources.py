import json,sys
from repair import HERE,load
rows,_=load()
items=sorted((r for r in rows if r['split']!='train'),key=lambda r:(r['split']!='val',r['id']))
assert len(items)==113
for i,row in enumerate(items,1):
 if int(sys.argv[1])<=i<=int(sys.argv[2]): print(f"{i} {row['text']['Original']}")
