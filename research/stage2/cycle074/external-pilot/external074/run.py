"""Run a published arithmetic sample through the unchanged native evaluator."""
import json
from pathlib import Path
from logos_stage2.external074 import adapt
from logos_stage2.benchmark050 import evaluate

root = Path(__file__).resolve().parent
source = 'https://github.com/google/BIG-bench/blob/main/bigbench/benchmark_tasks/simple_arithmetic_json/task.json'
data = adapt(json.loads((root/'examples.json').read_text()), source)
(root/'adapted.json').write_text(json.dumps(data, sort_keys=True, indent=2)+'\n')
report = evaluate(root/'adapted.json', root/'pilot.sqlite')
(root/'results.json').write_text(json.dumps(report, sort_keys=True, indent=2)+'\n')
print(json.dumps({k: report[k] for k in ('total','passed','evaluation_mode','independence_verified','stage_promotion','acceptance')}, sort_keys=True))
