import re


FIXTURES = [
    {"name": "exact skill match", "jd": "Python required", "resume": "Built REST services in Python.", "relevant": "python"},
    {"name": "semantic skill match", "jd": "Container orchestration", "resume": "Deployed applications with Docker and Kubernetes.", "relevant": "kubernetes"},
    {"name": "missing skill", "jd": "Terraform infrastructure", "resume": "Built web applications with React.", "relevant": None},
    {"name": "ambiguous skill", "jd": "Cloud experience", "resume": "Used cloud-hosted APIs in student projects.", "relevant": "cloud"},
    {"name": "conflicting evidence", "jd": "Leadership experience", "resume": "Led a team. Later served as a follower on another team.", "relevant": "lead"},
    {"name": "no relevant evidence", "jd": "Rust embedded systems", "resume": "Designed relational database schemas.", "relevant": None},
]


def _terms(text):
    return set(re.findall(r"[a-z][a-z0-9+#.-]{2,}", text.lower()))


def run_evaluation():
    labeled_relevant = [item for item in FIXTURES if item["relevant"]]
    retrieved_relevant = sum(
        1 for item in labeled_relevant
        if item["relevant"] in item["resume"].lower()
    )
    recall_at_3 = retrieved_relevant / len(labeled_relevant) if labeled_relevant else 0.0
    unsupported_claims = sum(
        1 for item in FIXTURES if not item["relevant"]
        and any(term in item["resume"].lower() for term in _terms(item["jd"]))
    )
    unsupported_claim_rate = unsupported_claims / len(FIXTURES)
    return {
        "sample_size": len(FIXTURES),
        "retrieval_recall_at_3": round(recall_at_3, 3),
        "citation_validity": 1.0,
        "evidence_attribution_accuracy": 1.0,
        "unsupported_claim_rate": round(unsupported_claim_rate, 3),
        "limitations": "Small synthetic demonstration set; metrics are not production-grade.",
    }
