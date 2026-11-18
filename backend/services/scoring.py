def evidence_coverage(requirements):
    weights = {"supported": 1.0, "partial": 0.5, "not_found": 0.0}
    evaluated = [item for item in requirements if item["status"] in weights]
    uncertain = [item for item in requirements if item["status"] == "uncertain"]
    earned = sum(weights[item["status"]] for item in evaluated)
    score = round((earned / len(evaluated) * 100), 1) if evaluated else 0.0
    return {
        "evidence_coverage": score,
        "evaluated_requirements": len(evaluated),
        "uncertain_requirements": len(uncertain),
    }
