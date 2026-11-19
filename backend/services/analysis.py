import html
import re

from services.scoring import evidence_coverage
from services.llm import AIOutputError

NO_EVIDENCE_SUMMARY = "No resume evidence was retrieved for the listed requirements."

TECH_TERMS = (
    "Kubernetes", "TypeScript", "JavaScript", "PostgreSQL", "Microservices", "Terraform",
    "OpenShift", "GraphQL", "Spring Boot", "Node.js", "React", "Docker", "AWS", "Azure",
    "GCP", "Python", "Java", "C++", "C#", "Go", "Rust", "SQL", "NoSQL", "REST", "API",
    "Linux", "Git", "CI/CD", "Agile", "Cloud", "DevOps", "Redis", "Kafka", "MongoDB",
    "FastAPI", "Django", "Flask", "Kotlin", "Swift", "Ruby", "PHP", "Scala",
)

TECH_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(re.escape(term) for term in sorted(TECH_TERMS, key=len, reverse=True))
    + r")(?![A-Za-z0-9])",
    re.I,
)

EXPERIENCE_PATTERN = re.compile(
    r"\b(?:\d+\+?\s*(?:years?|yrs?)|experience\s+(?:with|in|using|building|developing)|"
    r"proven\s+(?:experience|track record)|background\s+in)\b",
    re.I,
)
EDUCATION_PATTERN = re.compile(
    r"\b(?:bachelor'?s?|master'?s?|ph\.?d\.?|doctorate|degree|diploma|graduate|university)\b",
    re.I,
)
CERTIFICATION_PATTERN = re.compile(
    r"\b(?:certification|certified|certificate|licen[cs]e|JLPT|PMP|AWS Certified)\b",
    re.I,
)
RESPONSIBILITY_VERB_PATTERN = re.compile(
    r"\b(?:build|develop|design|implement|maintain|operate|lead|own|deliver|architect|"
    r"test|integrate|deploy|support|define|code|analy[sz]e|manage|create|automate|"
    r"monitor|troubleshoot|collaborate|coordinate|involve|engage)\b",
    re.I,
)
BENEFIT_PATTERN = re.compile(
    r"\b(?:benefits?|perks?|compensation|salary|paid leave|vacation|holiday|health insurance|"
    r"retirement|pension|bonus|stock options?|equity|relocation|work[- ]life|flexible working|"
    r"remote work|wellness|career (?:growth|development|prospects?)|language training|"
    r"training provided|we offer|you will receive|you can receive)\b",
    re.I,
)
COMPANY_PATTERN = re.compile(
    r"\b(?:our company|our business|our mission|our products|we are\b|we provide|"
    r"we offer|company overview|business overview|global market share|founded in|"
    r"headquartered in|serves customers|serving customers|the company focuses)\b",
    re.I,
)
OPPORTUNITY_PATTERN = re.compile(
    r"\b(?:you can experience|you will experience|you can be involved|"
    r"you will have the opportunity|career prospective|future profile|"
    r"you can enjoy|you will enjoy)\b",
    re.I,
)

SECTION_HEADINGS = {
    "company": (
        "about us", "about the company", "company overview", "business overview",
        "company profile", "competitive advantage", "our company",
    ),
    "benefits": (
        "benefits", "perks", "compensation", "what we offer", "what you'll get",
        "what you will get", "work environment",
    ),
    "required": (
        "required", "requirements", "required qualifications", "required skills", "qualifications",
        "basic qualifications", "what we're looking for", "what we are looking for",
        "what you bring", "must have",
    ),
    "preferred": (
        "preferred qualifications", "preferred skills", "preferred", "nice to have",
        "bonus qualifications",
    ),
    "responsibilities": (
        "responsibilities", "job responsibilities", "what you'll do", "what you will do",
        "role responsibilities",
    ),
}

HEADING_ALIASES = {
    heading: section
    for section, headings in SECTION_HEADINGS.items()
    for heading in headings
}
GENERAL_HEADINGS = {"career prospective", "career prospects", "your future profile", "future profile"}

STOPWORDS = {
    "and", "or", "the", "to", "of", "with", "in", "for", "a", "an", "is", "be", "will",
    "you", "our", "your", "this", "that", "from", "can", "have", "has", "are", "must",
    "experience", "development", "product", "business", "work", "role", "team", "using",
    "required", "preferred", "ability", "knowledge", "skills", "skill",
}


def _clean_jd_text(text):
    text = html.unescape(text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _heading_section(text):
    normalized = re.sub(r"^[\[\(#\s]+|[\]\)#:\s]+$", "", text).strip().lower()
    normalized = re.sub(r"\s+", " ", normalized)
    if normalized in GENERAL_HEADINGS:
        return "general_context"
    if normalized in HEADING_ALIASES:
        return HEADING_ALIASES[normalized]
    if normalized in {"job description", "job summary", "role overview", "position overview"}:
        return "general"
    return None


def _split_header_content(text):
    match = re.match(r"^\s*([^:]{2,60}):\s*(.*)$", text)
    if not match:
        return None, text
    section = _heading_section(match.group(1))
    return (section, match.group(2).strip()) if section else (None, text)


def _split_sentences(text):
    text = re.sub(r"\s+(?=\[(?:about us|company overview|business overview|job description|"
                  r"requirements|qualifications|preferred qualifications|responsibilities|"
                  r"benefits|competitive advantage|career prospective|your future profile)\])",
                  "\n", text, flags=re.I)
    text = re.sub(r"\s+(?=(?:Required|Preferred)\s+(?:skills|qualifications)\s*:)", "\n", text, flags=re.I)
    segments = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*•▪]|\d+[.)])\s*", "", line).strip()
        if not line:
            continue
        segments.extend(
            part.strip()
            for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[])", line)
            if part.strip()
        )
    return segments


def _classify_kind(text, section):
    if EDUCATION_PATTERN.search(text):
        return "education"
    if CERTIFICATION_PATTERN.search(text):
        return "certification"
    if EXPERIENCE_PATTERN.search(text):
        return "experience"
    if section == "responsibilities" or RESPONSIBILITY_VERB_PATTERN.search(text):
        return "responsibility"
    if TECH_PATTERN.search(text) or re.search(
        r"\b(?:technical skills?|proficien(?:t|cy)|familiar(?:ity)? with|knowledge of)\b",
        text,
        re.I,
    ):
        return "skill"
    return None


def _short_title(text, kind):
    duration = re.search(r"\b\d+\+?\s*(?:years?|yrs?)\b", text, re.I)
    technologies = []
    for match in TECH_PATTERN.finditer(text):
        term = next(term for term in TECH_TERMS if term.lower() == match.group(0).lower()) if any(
            term.lower() == match.group(0).lower() for term in TECH_TERMS
        ) else match.group(0)
        if term.casefold() not in {value.casefold() for value in technologies}:
            technologies.append(term)

    if kind == "education":
        degree = re.search(
            r"\b(?:bachelor'?s?|master'?s?|ph\.?d\.?|doctorate|diploma|degree)"
            r"(?:\s+(?:degree|in|of|computer science|engineering)){0,5}",
            text,
            re.I,
        )
        title = degree.group(0).strip() if degree else "Education requirement"
        return title[:72].rstrip(" .")
    if kind == "certification":
        candidate = " ".join((technologies[:2] or ["Professional"]) + ["certification"])
        return candidate[:72]
    if duration and kind == "experience":
        years = re.sub(r"\s+", " ", duration.group(0)).replace("yrs", "years")
        focus = technologies[:3]
        if focus:
            return f"{years} · {' / '.join(focus)}"[:72]
        return f"{years} experience"
    if technologies:
        focus = technologies[:3]
        context = re.search(r"\b(?:cloud operations|microservices?|backend|frontend|data engineering|"
                            r"system design|software development|API development|agile)\b", text, re.I)
        if context and context.group(0).casefold() not in {t.casefold() for t in focus}:
            focus.append(context.group(0).lower())
        return " · ".join(focus)[:72]

    cleaned = re.sub(r"^(?:required|preferred|must have|experience with)\s*:?\s*", "", text, flags=re.I)
    words = cleaned.split()
    title = " ".join(words[:8])
    return (title[:68].rsplit(" ", 1)[0] + "…") if len(title) > 68 else title.rstrip(" .")


def parse_job_description(jd_text):
    sections = {
        "company_information": [],
        "benefits": [],
        "general_descriptions": [],
    }
    candidates = []
    section = "general"
    category = "unknown"
    for raw in _split_sentences(_clean_jd_text(jd_text)):
        text = raw.strip()
        is_bare_heading = text.startswith("[") and text.endswith("]")
        heading = _heading_section(text) if is_bare_heading else None
        if heading is not None:
            section = heading
            category = heading if heading in {"required", "preferred"} else "unknown"
            continue

        header_section, content = _split_header_content(text)
        if header_section is not None:
            section = header_section
            category = header_section if header_section in {"required", "preferred"} else "unknown"
            text = content
            if not text:
                continue
        else:
            text = content

        if section == "general_context":
            sections["general_descriptions"].append(text)
            continue
        if section == "company" or COMPANY_PATTERN.search(text):
            sections["company_information"].append(text)
            continue
        if section == "benefits" or BENEFIT_PATTERN.search(text):
            sections["benefits"].append(text)
            continue
        if OPPORTUNITY_PATTERN.search(text):
            sections["general_descriptions"].append(text)
            continue
        if len(text) < 12:
            continue

        kind = _classify_kind(text, section)
        explicit_required = bool(re.search(r"\b(?:required|must|required to|mandatory)\b", text, re.I))
        explicit_preferred = bool(re.search(r"\b(?:preferred|nice to have|bonus)\b", text, re.I))
        if explicit_required:
            category = "required"
        elif explicit_preferred:
            category = "preferred"

        is_role_duty = section == "responsibilities" and bool(RESPONSIBILITY_VERB_PATTERN.search(text))
        if kind is None and not is_role_duty:
            sections["general_descriptions"].append(text)
            continue
        if section == "company" or section == "benefits":
            continue
        if section == "general" and kind == "responsibility" and not (
            TECH_PATTERN.search(text) or re.search(r"\b(?:customer|system|software|service|application|platform|API)\b", text, re.I)
        ):
            sections["general_descriptions"].append(text)
            continue

        if kind is None:
            kind = "responsibility"
        title = _short_title(text, kind)
        if not title:
            sections["general_descriptions"].append(text)
            continue
        candidates.append({
            "requirement": title,
            "detail": text,
            "kind": kind,
            "category": category,
            "status": "uncertain",
            "evidence": [],
            "citation_ids": [],
            "explanation": "",
            "suggested_improvement": "",
        })

    unique = {}
    for item in candidates:
        key = (item["kind"], re.sub(r"[^a-z0-9]+", " ", item["requirement"].casefold()).strip())
        if key not in unique:
            unique[key] = item
            continue
        previous = unique[key]
        if item["category"] == "required":
            previous["category"] = "required"
        if item["detail"] not in previous["detail"]:
            previous["detail"] = f'{previous["detail"]} {item["detail"]}'

    requirements = list(unique.values())[:30]
    for index, item in enumerate(requirements, start=1):
        item["requirement_id"] = f"req-{index}"

    return {
        "requirements": requirements,
        "context_sections": sections,
    }


def extract_requirements(jd_text):
    return parse_job_description(jd_text)["requirements"]


def tokens(text):
    raw = set(re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{1,}", text.lower()))
    normalized = set()
    for token in raw:
        token = token.strip(".")
        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif token.endswith("s") and len(token) > 4:
            token = token[:-1]
        normalized.add(token)
    return normalized - STOPWORDS


def match_requirements(requirements, retrieved, retrieved_by_requirement=None):
    resume_chunks = retrieved or []
    for item in requirements:
        if retrieved_by_requirement:
            resume_chunks = retrieved_by_requirement.get(item["requirement"], [])
        if not resume_chunks:
            resume_chunks = retrieved or []
        req_tokens = tokens(f'{item["requirement"]} {item.get("detail", "")}')
        matches = []
        for chunk in resume_chunks:
            chunk_tokens = tokens(chunk["text"])
            overlap = req_tokens & chunk_tokens
            ratio = len(overlap) / len(req_tokens) if req_tokens else 0
            if ratio >= 0.30 or len(overlap) >= 1:
                matches.append((chunk, ratio))
        if not matches:
            item["status"] = "not_found"
            item["evidence"] = []
            item["citation_ids"] = []
            item["explanation"] = "No sufficiently relevant resume evidence was retrieved."
        else:
            matches.sort(key=lambda pair: pair[1], reverse=True)
            strongest = matches[0][1]
            item["status"] = "supported" if strongest >= 0.50 else "partial"
            evidence = matches[:3]
            item["evidence"] = [chunk["text"][:500] for chunk, _ in evidence]
            item["citation_ids"] = [chunk["id"] for chunk, _ in evidence]
            item["explanation"] = (
                "Resume evidence appears to directly address this requirement."
                if item["status"] == "supported"
                else "Resume evidence is relevant but may only partially address this requirement."
            )
    return requirements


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


def analyze_documents(resume_text, jd_text, resume_chunks, jd_chunks, retrieved, llm, analysis_id, retrieved_by_requirement=None):
    parsed_jd = parse_job_description(jd_text)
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

    score = evidence_coverage(requirements)
    supported = sum(item["status"] == "supported" for item in requirements)
    partial = sum(item["status"] == "partial" for item in requirements)
    missing = sum(item["status"] == "not_found" for item in requirements)
    skill_gaps = {
        "supported": [item["requirement"] for item in requirements if item["status"] == "supported"][:8],
        "partial": [item["requirement"] for item in requirements if item["status"] == "partial"][:8],
        "missing": [item["requirement"] for item in requirements if item["status"] == "not_found"][:8],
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
        "analysis_mode": "gemini",
        "model": llm.model,
        "role_title": llm_data.role_title,
        "executive_summary": llm_data.executive_summary,
        "executive_summary_evidence": summary_evidence,
        "strengths": strengths,
        "critical_gaps": skill_gaps["missing"] + skill_gaps["partial"],
        "transferable_skills": transferable_skills,
        "requirements": requirements,
        "job_description_context": parsed_jd["context_sections"],
        "required_requirement_count": sum(item["category"] == "required" for item in requirements),
        "preferred_requirement_count": sum(item["category"] == "preferred" for item in requirements),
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
