"""Evidence coverage uses every extracted criterion, including unresolved items."""
POINTS = {"supported": 1.0, "partial": 0.5, "not_found": 0.0, "uncertain": 0.0}


def evidence_coverage(requirements):
    def percentage(items):
        if not items:
            return None
        return round(100 * sum(POINTS[item["status"]] for item in items) / len(items), 1)

    def evaluated(items):
        return sum(item["status"] != "uncertain" for item in items)

    result = {
        "scoring_version": 2,
        "evidence_coverage": percentage(requirements),
        "total_requirements": len(requirements),
        "evaluated_requirements": evaluated(requirements),
        "uncertain_requirements": len(requirements) - evaluated(requirements),
    }
    for category, prefix in (("required", "mandatory"), ("preferred", "preferred")):
        subset = [item for item in requirements if item.get("category") == category]
        result[f"{prefix}_coverage"] = percentage(subset)
        result[f"{prefix}_evaluated_requirements"] = evaluated(subset)
        result[f"{category}_requirement_count"] = len(subset)
    return result
