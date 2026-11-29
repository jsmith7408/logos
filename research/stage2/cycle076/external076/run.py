"""Public benchmark diagnostic; no claim of certified held-out independence."""
import json
from pathlib import Path
from logos_stage2.expression076 import request
from logos_stage2 import dispatch
root=Path(__file__).resolve().parent
rows=[]
for line in (root/'examples.tsv').read_text().splitlines():
    source,target=line.split('\t'); req=request(source); actual=dispatch(req)
    passed=actual.get('status')=='completed' and actual['trace'][-1].get('value')==target
    rows.append(dict(input=source,expected=target,request=req,actual=actual,passed=passed))
report=dict(total=len(rows),passed=sum(r['passed'] for r in rows),independence_verified=False,acceptance_eligible=False,rows=rows)
(root/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='rows'},sort_keys=True))
assert report['total']==report['passed']
