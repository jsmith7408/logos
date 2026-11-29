"""Parser/dispatch pilot, explicitly outside independent acceptance scoring."""
import json
from pathlib import Path
from logos_stage2.external075 import request
from logos_stage2 import dispatch
from logos_stage2.semantic054 import fingerprint
p=Path(__file__).resolve().parent
rows=[]; unique=set()
for line in (p/'examples.tsv').read_text().splitlines():
    text,target=line.split('\t')
    req=request(text); expected={'True':True,'False':False}[target]
    actual=dispatch(req); unique.add(fingerprint(req))
    rows.append(dict(input=text,expected=expected,actual=actual,passed=actual.get('status')=='solved' and actual.get('value') is expected))
report=dict(total=len(rows),passed=sum(r['passed'] for r in rows),semantic_classes=len(unique),acceptance_eligible=False,independence_verified=False,rows=rows)
(p/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='rows'},sort_keys=True))
