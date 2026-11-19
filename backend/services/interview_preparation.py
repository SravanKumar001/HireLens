import re

from services.llm import AIOutputError


GENERIC_QUESTION_PATTERN = re.compile(
    r"^(?:tell me about yourself|walk me through your resume|"
    r"why should we hire you|why do you want this job|"
    r"where do you see yourself in five years)\b",
    re.I,
)
PAST_EXPERIENCE_PATTERN = re.compile(
    r"\b(?:tell me about a time|describe a project|what did you|"
    r"how did you|walk me through|when have you)\b",
    re.I,
)


def _normalized(text):
    return " ".join((text or "").split()).casefold()


def _requirement_evidence(requirement):
    if requirement.get("status") not in {"supported", "partial"}:
        return []
    sources = requirement.get("evidence_sources") or []
    if sources:
        return [
            source for source in sources
            if source.get("citation_id") and source.get("quote")
        ][:3]

    citations = requirement.get("citation_ids") or []
    quotes = requirement.get("evidence") or []
    return [
        {"citation_id": citation_id, "quote": quote}
        for citation_id, quote in zip(citations, quotes)
        if citation_id and quote
    ][:3]


def generate_interview_questions(analysis, llm):
    requirements = analysis.get("requirements") or []
    if not requirements:
        return []

    requirements_by_id = {}
    eligible_requirements = []
    evidence_by_requirement = {}
    resume_evidence = []
    seen_evidence_pairs = set()
    retrieved_by_id = {
        item.get("id"): item
        for item in analysis.get("retrieved_evidence", [])
        if item.get("id")
    }
    for item in requirements:
        requirement_id = item.get("requirement_id")
        if not requirement_id or requirement_id in requirements_by_id:
            raise AIOutputError()
        requirements_by_id[requirement_id] = item
        evidence = _requirement_evidence(item)
        evidence_by_requirement[requirement_id] = {
            source["citation_id"] for source in evidence
        }
        for source in evidence:
            evidence_pair = (requirement_id, source["citation_id"])
            if evidence_pair in seen_evidence_pairs:
                continue
            seen_evidence_pairs.add(evidence_pair)
            retrieved = retrieved_by_id.get(source["citation_id"], {})
            resume_evidence.append({
                "requirement_id": requirement_id,
                "citation_id": source["citation_id"],
                "quote": source["quote"],
                "excerpt": retrieved.get("text", source["quote"]),
                "filename": source.get("filename", ""),
                "section": source.get("section", ""),
                "page": source.get("page"),
            })
        eligible_requirements.append({
            "requirement_id": requirement_id,
            "requirement": item["requirement"],
            "detail": item.get("detail", ""),
            "kind": item.get("kind", "skill"),
            "category": item.get("category", "unknown"),
            "status": item["status"] if evidence or item["status"] not in {"supported", "partial"} else "uncertain",
        })

    generated = llm.generate_interview_questions(eligible_requirements, resume_evidence)
    questions = []
    seen_questions = set()
    for item in generated.questions:
        requirement = requirements_by_id.get(item.related_requirement_id)
        if not requirement:
            raise AIOutputError()
        normalized_question = _normalized(item.question)
        if normalized_question in seen_questions or GENERIC_QUESTION_PATTERN.search(item.question.strip()):
            raise AIOutputError()
        seen_questions.add(normalized_question)

        allowed_evidence = evidence_by_requirement[item.related_requirement_id]
        if not set(item.evidence_ids).issubset(allowed_evidence):
            raise AIOutputError()
        if requirement["status"] in {"not_found", "uncertain"} and item.evidence_ids:
            raise AIOutputError()
        if PAST_EXPERIENCE_PATTERN.search(item.question):
            if requirement["status"] in {"not_found", "uncertain"} or not item.evidence_ids:
                raise AIOutputError()
        if item.category == "technical" and not item.key_technical_concepts:
            raise AIOutputError()

        question_evidence = [
            source for source in resume_evidence
            if source["requirement_id"] == item.related_requirement_id
            and source["citation_id"] in item.evidence_ids
        ]
        questions.append({
            "question": item.question,
            "category": item.category,
            "difficulty": item.difficulty,
            "related_requirement_id": item.related_requirement_id,
            "related_requirement": requirement["requirement"],
            "requirement_status": requirement["status"],
            "why_it_matters": item.why_it_matters,
            "suggested_answer_structure": item.suggested_answer_structure,
            "key_technical_concepts": item.key_technical_concepts,
            "evidence": question_evidence,
        })

    categories = {item["category"] for item in questions}
    if categories != {"technical", "behavioral"}:
        raise AIOutputError()
    return questions
