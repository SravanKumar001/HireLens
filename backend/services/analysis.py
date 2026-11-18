import json
import re
from collections import Counter

from services.scoring import evidence_coverage

STOPWORDS = {
    "and", "or", "the", "to", "of", "with", "in", "for", "a", "an", "is", "be", "will", "must",
    "you", "our", "your", "this", "that", "from", "can", "have", "has", "are", "will",
    "experience", "development", "product", "business", "work", "role", "team",
}


def extract_requirements(jd_text):
    heading_pattern = re.compile(
        r"^(job description|business overview|competitive advantage|career prospective|"
        r"your future profile|background and purpose|qualifications|requirements|"
        r"responsibilities|preferred|required|\[[^]]+\])$",
        re.I,
    )
    lines = re.split(r"[\r\n]+|(?<=[.!?])\s+(?=[A-Z])", jd_text)
    candidates = []
    current_category = "unknown"
    for raw_line in lines:
        line = re.sub(r"^[-*•\d.)\s]+", "", raw_line).strip()
        if not line:
            continue
        lowered = line.lower()
        if heading_pattern.match(line.strip()) or len(line.strip("[] ").split()) <= 2:
            if "required" in lowered or "qualification" in lowered:
                current_category = "required"
            elif "preferred" in lowered:
                current_category = "preferred"
            continue
        if len(line) < 25 or len(line) > 500:
            continue
        category = current_category
        if any(word in lowered for word in ["must have", "required", "must", "mandatory"]):
            category = "required"
        elif any(word in lowered for word in ["preferred", "nice to have", "bonus"]):
            category = "preferred"
        candidates.append((line, category))
    if not candidates:
        sentences = re.split(r"(?<=[.!?])\s+", jd_text)
        candidates = [(sentence.strip(), "unknown") for sentence in sentences if len(sentence.strip()) >= 12][:12]
    unique = []
    seen = set()
    for text, category in candidates:
        key = text.lower()
        if key not in seen:
            seen.add(key)
            unique.append({"requirement": text, "category": category, "status": "uncertain"})
    return unique[:20]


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
        req_tokens = tokens(item["requirement"])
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


def demo_interviews(requirements):
    labels = [item["requirement"] for item in requirements[:8]]
    questions = [
        {"question": "Walk me through your most relevant project and the technical decisions you made.", "type": "project", "hint": "Use situation, action, result, and verify every metric."},
        {"question": "Which parts of the listed role requirements are strongest in your background?", "type": "role", "hint": "Reference actual resume evidence and acknowledge gaps conservatively."},
        {"question": "How would you troubleshoot a production issue in this area?", "type": "scenario", "hint": "Discuss observation, isolation, rollback, verification, and communication."},
        {"question": "Explain a technical challenge you solved and what you learned.", "type": "technical", "hint": "Keep claims grounded in documented project work."},
    ]
    for index, requirement in enumerate(labels[:4], start=5):
        questions.append({
            "question": f"How would you demonstrate or apply: {requirement[:180]}?",
            "type": "technical",
            "hint": "Prepare a concise example or explain the underlying concept.",
        })
    return questions[:12]


def analyze_documents(resume_text, jd_text, resume_chunks, jd_chunks, retrieved, llm, analysis_id, retrieved_by_requirement=None):
    requirements = extract_requirements(jd_text)
    requirements = match_requirements(requirements, retrieved, retrieved_by_requirement)
    llm_data = None
    if llm.client:
        prompt = (
            "Analyze the supplied resume and job description using only the retrieved evidence excerpts. "
            "Do not invent information. Return JSON with role_title, requirements, skill_gaps, improvements, interviews, "
            "and analysis_mode='gemini'. Resume evidence: " +
            json.dumps(retrieved) +
            "\nJob description:\n" + jd_text[:8000]
        )
        try:
            text = llm.generate_json(prompt)
            if text:
                llm_data = json.loads(text)
        except Exception:
            llm_data = None

    if llm_data and isinstance(llm_data.get("requirements"), list):
        # Preserve citations by accepting only requirements returned with valid citation IDs.
        valid_ids = {chunk["id"] for chunk in retrieved}
        cleaned = []
        for item in llm_data["requirements"][:20]:
            status = item.get("status")
            if status not in {"supported", "partial", "not_found", "uncertain"}:
                continue
            ids = [cid for cid in item.get("citation_ids", []) if cid in valid_ids]
            cleaned.append({
                "requirement": str(item.get("requirement", ""))[:500],
                "category": item.get("category", "unknown") if item.get("category") in {"required", "preferred", "unknown"} else "unknown",
                "status": status,
                "evidence": [str(value)[:500] for value in item.get("evidence", [])][:3],
                "citation_ids": ids,
                "explanation": str(item.get("explanation", ""))[:500],
                "suggested_improvement": str(item.get("suggested_improvement", ""))[:500],
            })
        if cleaned:
            requirements = cleaned
            mode = "gemini"
        else:
            mode = "deterministic-demo"
    else:
        mode = "deterministic-demo"

    score = evidence_coverage(requirements)
    supported = sum(item["status"] == "supported" for item in requirements)
    partial = sum(item["status"] == "partial" for item in requirements)
    missing = sum(item["status"] == "not_found" for item in requirements)
    title_match = re.search(r"(?im)^(?:job title|title|role|position)\s*[:\-]\s*(.+)$", jd_text)
    role_title = title_match.group(1).strip() if title_match else ""
    if not role_title:
        jd_lower = jd_text.lower()
        if "cloud" in jd_lower and ("backend" in jd_lower or "microservice" in jd_lower or "java" in jd_lower):
            role_title = "Cloud Backend Engineer"
        elif "backend" in jd_lower or "microservice" in jd_lower:
            role_title = "Backend Engineer"
        elif "frontend" in jd_lower or "react" in jd_lower:
            role_title = "Frontend Engineer"
        elif "data engineer" in jd_lower or ("data" in jd_lower and "python" in jd_lower):
            role_title = "Data Engineer"
        else:
            role_title = "Target Role"

    if llm_data:
        role_title = str(llm_data.get("role_title") or role_title)[:150]
        skill_gaps = llm_data.get("skill_gaps", [])
        improvements = llm_data.get("improvements", [])
        interviews = llm_data.get("interviews", demo_interviews(requirements))
    else:
        skill_gaps = {
            "supported": [r["requirement"] for r in requirements if r["status"] == "supported"][:8],
            "partial": [r["requirement"] for r in requirements if r["status"] == "partial"][:8],
            "missing": [r["requirement"] for r in requirements if r["status"] == "not_found"][:8],
            "learning": [r["requirement"] for r in requirements[:5]],
        }
        improvements = [
            {"area": "Project bullets", "suggestion": "Use action + technology + measurable outcome; verify the metric before adding it.", "investigate": "Execution time, adoption, accuracy, or scale"},
            {"area": "Technical descriptions", "suggestion": "Explain the problem, implementation choice, and trade-off rather than listing tools.", "investigate": "Your specific contribution and technical decision"},
            {"area": "Keywords", "suggestion": "Add only requirements your resume evidence genuinely supports.", "investigate": "Tools and concepts you can discuss confidently"},
        ]
        interviews = demo_interviews(requirements)

    return {
        "analysis_mode": mode,
        "role_title": role_title,
        "requirements": requirements,
        "supported_requirements": supported,
        "partial_requirements": partial,
        "missing_requirements": missing,
        "skill_gaps": skill_gaps,
        "improvements": improvements,
        "interview_questions": interviews,
        "retrieved_evidence": retrieved,
        **score,
    }
