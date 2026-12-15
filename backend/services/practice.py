"""Offline interview practice and conservative editing suggestions."""
import re

from services.resume_improvements import extract_resume_bullets
from services.matching import assess_quote


def practice_questions(requirements):
    questions = []
    ordered = sorted(requirements, key=lambda item: item["category"] != "required")
    for index, item in enumerate(ordered[:8]):
        topic = item["requirement"].rstrip(".")
        evidence = item.get("evidence_sources", []) if item["status"] in ("supported", "partial") else []
        if evidence:
            quote = evidence[0]["quote"]
            excerpt = quote if len(quote) <= 140 else quote[:137].rsplit(" ", 1)[0] + "…"
            if index % 2:
                prompt = f'“{excerpt}” What was your own contribution, and how did you explain a decision about {topic} to someone else?'
            else:
                prompt = f'“{excerpt}” How did you use {topic} here, and how did you check the result?'
            steps = ["Describe the project and your role.", "Explain one decision you made.",
                     "Give a result you can verify and one limitation."]
        elif index % 2:
            prompt = f"How would you work with a teammate to close a knowledge gap around {topic}?"
            steps = ["State what you already know.", "Plan a small task and ask for feedback.",
                     "Explain how you would check your progress."]
        else:
            prompt = f"The role calls for {topic}. How would you demonstrate this in a small project?"
            steps = ["Define a concrete use case.", "Choose an approach and discuss a trade-off.",
                     "Describe a test that would show it works."]
        questions.append({
            "category": "behavioral" if index % 2 else "technical",
            "difficulty": "medium", "question": prompt, "related_requirement": topic,
            "related_requirement_id": item["requirement_id"], "evidence": evidence,
            "why_it_matters": f"This comes from the job description. {item['explanation']}",
            "suggested_answer_structure": steps, "key_technical_concepts": [],
        })
    return questions


def editing_suggestions(resume, requirements):
    results = []
    for index, line in enumerate(extract_resume_bullets(resume)):
        match = next((r for r in requirements if r["status"] in {"supported", "partial"}
                      and assess_quote(r["detail"], line) in {"supported", "partial"}), None)
        if not match:
            continue
        revised = re.sub(r"(?i)\bin order to\b", "to", line)
        revised = re.sub(r"(?i)\butilizing\b", "using", revised)
        revised = re.sub(r"(?i)^(?:i )?was responsible for\b", "Responsible for", revised)
        revised = revised[0].upper() + revised[1:]
        if revised[-1] not in ".!?":
            revised += "."
        if revised != line:
            results.append({
                "id": f"edit-{index}", "original_bullet": line, "suggested_bullet": revised,
                "explanation": "Tightened wording or standardized capitalization and punctuation.",
                "priority": "medium", "facts_to_verify": [],
                "related_requirement_id": match["requirement_id"],
                "related_requirement": match["requirement"],
            })
    return results[:10]
