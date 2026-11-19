def evidence_coverage(requirements):
    weights = {"supported": 1.0, "partial": 0.5, "not_found": 0.0}
    evaluated = [item for item in requirements if item["status"] in weights]
    uncertain = [item for item in requirements if item["status"] == "uncertain"]
    earned = sum(weights[item["status"]] for item in evaluated)
    score = round((earned / len(evaluated) * 100), 1) if evaluated else 0.0
    required = [item for item in evaluated if item.get("category") == "required"]
    preferred = [item for item in evaluated if item.get("category") == "preferred"]

    def category_coverage(items):
        points = sum(weights[item["status"]] for item in items)
        return {
            "coverage": round(points / len(items) * 100, 1) if items else None,
            "evaluated": len(items),
        }

    required_result = category_coverage(required)
    preferred_result = category_coverage(preferred)
    return {
        "evidence_coverage": score,
        "evaluated_requirements": len(evaluated),
        "uncertain_requirements": len(uncertain),
        "mandatory_coverage": required_result["coverage"],
        "mandatory_evaluated_requirements": required_result["evaluated"],
        "preferred_coverage": preferred_result["coverage"],
        "preferred_evaluated_requirements": preferred_result["evaluated"],
    }
