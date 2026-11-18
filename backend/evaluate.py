import json
from services.evaluation import run_evaluation

print(json.dumps(run_evaluation(), indent=2))
