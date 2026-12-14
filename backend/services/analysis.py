import html

from services.requirements import TECH_PATTERN, extract_requirements, parse_job_description
from services.matching import assess_quote, match_requirements
from services.scoring import evidence_coverage
from services.llm import AIOutputError

NO_EVIDENCE_SUMMARY = "No resume evidence was retrieved for the listed requirements."


def analyze_locally(parsed, role_title, retrieved, by_requirement):
    requirements = match_requirements(parsed["requirements"], retrieved, by_requirement)
    strengths = [
        {"claim": item["requirement"], "evidence": item["evidence_sources"]}
        for item in requirements if item["status"] == "supported"
    ]
    suggestions = {
        "not_found": "If you have relevant experience, add a specific project and your contribution. Otherwise, treat this as a learning goal.",
        "partial": "Expand the cited example with your role, tools, and the outcome you can verify.",
        "uncertain": "Clarify whether you used this skill in a project or are still learning it.",
    }
    gaps = [item for item in requirements if item["status"] in suggestions]
    gaps.sort(key=lambda item: item["category"] != "required")
    recommendations = [
        {
            "title": item["requirement"],
            "suggestion": suggestions[item["status"]],
            "related_requirements": [item["detail"]],
            "priority": "high" if item["category"] == "required" else "medium",
            "facts_to_verify": [],
        }
        for item in gaps
    ]
    summary = f"Your resume directly matches {len(strengths)} of {len(requirements)} criteria."
    if gaps:
        summary += f" Review the evidence for {gaps[0]['requirement'].rstrip('.')} first."
    else:
        summary += " Check that your examples describe what you contributed."
    return _report(
        parsed, retrieved, "local", None, role_title or "Resume review", summary,
        [item["evidence"][0] for item in strengths[:3]], strengths, [], recommendations,
    )


def _normalized_excerpt(text):
    return " ".join(html.unescape(text).split())


def _validate_quote(quote, chunks_by_id):
    chunk = chunks_by_id.get(quote.citation_id)
    if not chunk:
        raise AIOutputError()
    if _normalized_excerpt(quote.quote) not in _normalized_excerpt(chunk["text"]):
        raise AIOutputError()
    return {
        "citation_id": quote.citation_id,
        "quote": quote.quote,
        "filename": chunk.get("filename", ""),
        "section": chunk.get("section", ""),
        "page": chunk.get("page"),
    }


def analyze_documents(resume_text, jd_text, resume_chunks, jd_chunks, retrieved, llm, analysis_id, retrieved_by_requirement=None, parsed_jd=None):
    parsed_jd = parsed_jd or parse_job_description(jd_text)
    requirements = parsed_jd["requirements"]
    evidence_by_requirement = {
        item["requirement_id"]: (
            retrieved_by_requirement.get(item["requirement_id"], [])
            if retrieved_by_requirement is not None
            else retrieved
        )
        for item in requirements
    }
    llm_data = llm.generate_analysis(requirements, evidence_by_requirement)
    expected_ids = {item["requirement_id"] for item in requirements}
    decisions = {}
    for decision in llm_data.requirements:
        if decision.requirement_id not in expected_ids or decision.requirement_id in decisions:
            raise AIOutputError()
        decisions[decision.requirement_id] = decision
    if set(decisions) != expected_ids:
        raise AIOutputError()

    for requirement in requirements:
        decision = decisions[requirement["requirement_id"]]
        allowed_chunks = evidence_by_requirement[requirement["requirement_id"]]
        allowed_by_id = {chunk["id"]: chunk for chunk in allowed_chunks}
        citations = [_validate_quote(item, allowed_by_id) for item in decision.evidence]
        if decision.status in {"supported", "partial"} and not citations:
            raise AIOutputError()
        if decision.status == "not_found" and citations:
            raise AIOutputError()
        if decision.status in {"supported", "partial"}:
            # Authentic quotes can still be irrelevant. Re-run locally when a
            # provider assigns credit without a matching term or explicit duration.
            relevance = assess_quote(requirement["detail"], " ".join(c["quote"] for c in citations))
            if relevance in {"not_found", "uncertain"}:
                raise AIOutputError()
            if decision.status == "supported" and relevance != "supported":
                raise AIOutputError()
        requirement.update({
            "status": decision.status,
            "evidence": [item["quote"] for item in citations],
            "citation_ids": [item["citation_id"] for item in citations],
            "evidence_sources": citations,
            "explanation": decision.explanation,
        })

    all_resume_chunks = {
        chunk["id"]: chunk
        for chunks in evidence_by_requirement.values()
        for chunk in chunks
    }
    summary_evidence = [
        _validate_quote(item, all_resume_chunks) for item in llm_data.summary_evidence
    ]
    if all_resume_chunks and not summary_evidence:
        raise AIOutputError()
    if not all_resume_chunks and (
        summary_evidence or llm_data.executive_summary != NO_EVIDENCE_SUMMARY
    ):
        raise AIOutputError()

    strengths = []
    for strength in llm_data.strengths:
        citations = [_validate_quote(item, all_resume_chunks) for item in strength.evidence]
        strengths.append({"claim": strength.claim, "evidence": citations})

    transferable_skills = []
    for skill in llm_data.transferable_skills:
        if skill.related_requirement_id not in expected_ids:
            raise AIOutputError()
        citations = [_validate_quote(item, all_resume_chunks) for item in skill.evidence]
        transferable_skills.append({
            "skill": skill.skill,
            "related_requirement_id": skill.related_requirement_id,
            "rationale": skill.rationale,
            "evidence": citations,
        })

    recommendations = []
    requirement_by_id = {item["requirement_id"]: item for item in requirements}
    for recommendation in llm_data.recommendations:
        if any(item not in expected_ids for item in recommendation.related_requirement_ids):
            raise AIOutputError()
        recommendations.append({
            "title": recommendation.title,
            "suggestion": recommendation.suggestion,
            "related_requirements": [
                requirement_by_id[item]["requirement"] for item in recommendation.related_requirement_ids
            ],
            "priority": recommendation.priority,
            "facts_to_verify": recommendation.facts_to_verify,
        })

    return _report(
        parsed_jd, retrieved, "gemini", llm.model, llm_data.role_title,
        llm_data.executive_summary, summary_evidence, strengths, transferable_skills, recommendations,
    )


def _report(parsed_jd, retrieved, mode, model, title, summary, summary_evidence,
            strengths, transferable_skills, recommendations):
    requirements = parsed_jd["requirements"]
    score = evidence_coverage(requirements)
    supported = sum(item["status"] == "supported" for item in requirements)
    partial = sum(item["status"] == "partial" for item in requirements)
    missing = sum(item["status"] == "not_found" for item in requirements)
    skill_gaps = {
        "supported": [item["requirement"] for item in requirements if item["status"] == "supported"],
        "partial": [item["requirement"] for item in requirements if item["status"] == "partial"],
        "missing": [item["requirement"] for item in requirements if item["status"] == "not_found"],
        "learning": [item["title"] for item in recommendations[:5]],
    }
    improvements = [
        {
            "area": item["title"],
            "suggestion": item["suggestion"],
            "investigate": "; ".join(item["facts_to_verify"])
            or "Confirm this suggestion matches your actual experience.",
        }
        for item in recommendations
    ]

    return {
        "analysis_mode": mode,
        "model": model,
        "role_title": title,
        "executive_summary": summary,
        "executive_summary_evidence": summary_evidence,
        "strengths": strengths,
        "critical_gaps": skill_gaps["missing"] + skill_gaps["partial"],
        "transferable_skills": transferable_skills,
        "requirements": requirements,
        "job_description_context": parsed_jd["context_sections"],
        "supported_requirements": supported,
        "partial_requirements": partial,
        "missing_requirements": missing,
        "skill_gaps": skill_gaps,
        "improvements": improvements,
        "recommendations": recommendations,
        "interview_questions": [],
        "retrieved_evidence": retrieved,
        **score,
    }
