"""Repeatable checks of local matching against hand-labelled synthetic passages."""
from services.matching import match_requirements, rank_passages
from services.requirements import extract_requirements

# Each case identifies the relevant source among plausible distractors.
PASSAGES = {
    "web": "Built Python REST APIs with FastAPI.",
    "storage": "Designed indexes in Postgres and wrote SQL queries.",
    "platform": "Managed K8s clusters on Amazon Web Services.",
    "ui": "Developed React.js components using JavaScript and CSS.",
    "systems": "Wrote a C++ memory profiler.",
    "duration": "Used Java for 2 years in the payments team.",
    "training": "Currently learning Terraform.",
    "security": "Investigated SIEM alerts in Splunk during incident response.",
    "research": "Trained image classifiers using PyTorch.",
    "support": "Mentored three new engineers during onboarding.",
}
FIXTURES = [
    # requirement, relevant passage, expected assessment
    ("Python", "web", "supported"),
    ("PostgreSQL", "storage", "supported"),
    ("AWS", "platform", "supported"),
    ("React", "ui", "supported"),
    ("Kubernetes", "platform", "supported"),
    ("C++", "systems", "supported"),
    ("C#", None, "not_found"),
    ("3+ years of Java", "duration", "partial"),
    ("Terraform", "training", "uncertain"),
    ("JavaScript", "ui", "supported"),
    ("SIEM", "security", "supported"),
    ("Splunk", "security", "supported"),
    ("SQL", "storage", "supported"),
    ("PyTorch", "research", "supported"),
    ("Redis", None, "not_found"),
    ("Java or Kotlin", "duration", "supported"),
    ("Team leadership", "support", "partial"),
    ("Container orchestration", "platform", "supported"),
    ("Power BI", None, "not_found"),
    ("REST APIs", "web", "supported"),
]


def _ratio(numerator, denominator):
    return round(numerator / denominator, 3) if denominator else None


def run_evaluation():
    chunks = [{"id": key, "text": value} for key, value in PASSAGES.items()]
    relevant = retrieved = correct = citations = valid = attributed = claims = unsupported = 0
    misses = []
    for detail, expected_source, expected_status in FIXTURES:
        relevant += expected_source is not None
        criteria = extract_requirements("Required skills: " + detail)
        if len(criteria) != 1:
            misses.append(detail)
            continue
        item = criteria[0]
        candidates = rank_passages(item, chunks, limit=3)
        retrieved += expected_source in [chunk["id"] for chunk in candidates]
        match_requirements(criteria, chunks, {item["requirement_id"]: candidates})
        correct += item["status"] == expected_status
        if item["status"] != expected_status:
            misses.append(detail)
        for source in item["evidence_sources"]:
            citations += 1
            valid += source["quote"] in PASSAGES.get(source["citation_id"], "")
            attributed += source["citation_id"] == expected_source
        if item["status"] in {"supported", "partial"}:
            claims += 1
            unsupported += (expected_source not in item["citation_ids"]
                            or expected_status in {"not_found", "uncertain"}
                            or (item["status"] == "supported" and expected_status == "partial"))
    return {
        "sample_size": len(FIXTURES),
        "retrieval_recall_at_3": _ratio(retrieved, relevant),
        "classification_accuracy": _ratio(correct, len(FIXTURES)),
        "citation_validity": _ratio(valid, citations),
        "evidence_attribution_accuracy": _ratio(attributed, citations),
        "unsupported_claim_rate": _ratio(unsupported, claims),
        "citation_count": citations,
        "classification_misses": misses,
        "limitations": "Synthetic local matching checks only. No estimate of real-world or Gemini accuracy.",
    }
