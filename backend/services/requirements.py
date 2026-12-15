"""Extract scorable criteria while preserving the original wording for review."""
import html
import re

TECH_TERMS = (
    "Kubernetes", "TypeScript", "JavaScript", "PostgreSQL", "Microservices", "Terraform",
    "OpenShift", "GraphQL", "Spring Boot", "Node.js", "React", "Docker", "AWS", "Azure",
    "GCP", "Python", "Java", "C++", "C#", "Go", "Rust", "SQL", "NoSQL", "REST", "API",
    "Linux", "Git", "CI/CD", "Agile", "Cloud", "DevOps", "Redis", "Kafka", "MongoDB",
    "SIEM", "Splunk", "SOC", "Incident response", "Threat detection", "Log analysis",
    "Wireshark", "Power BI", "Excel", "Tableau", "Pandas", "NumPy", "PyTorch", "TensorFlow",
    "Machine learning", "Deep learning", "NLP", "Scikit-learn", "LLMs", "RAG", "Data structures",
    "Algorithms", "Computer networks", "Bash", "PowerShell", "C", ".NET",
    "HTML", "CSS", "Vue", "Angular", "Next.js", "Express", "MySQL", "SQLite", "Oracle",
    "Jenkins", "GitHub Actions", "GitHub", "Ansible", "JUnit", "Pytest", "Selenium", "Figma",
    "FastAPI", "Django", "Flask", "Kotlin", "Swift", "Ruby", "PHP", "Scala",
)

ALIASES = {
    "K8s": "Kubernetes", "JS": "JavaScript", "TS": "TypeScript", "Golang": "Go",
    "React.js": "React", "ReactJS": "React", "NodeJS": "Node.js", "Postgres": "PostgreSQL",
    "Amazon Web Services": "AWS", "Google Cloud Platform": "GCP", "dotnet": ".NET",
    "C sharp": "C#", "LLM": "LLMs", "scikit learn": "Scikit-learn", "APIs": "API",
    "microservice": "Microservices", "RESTful": "REST", "ML": "Machine learning",
}
CANONICAL = {name.casefold(): name for name in TECH_TERMS}
CANONICAL.update({name.casefold(): value for name, value in ALIASES.items()})
TECH_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(re.escape(term) for term in sorted(CANONICAL, key=len, reverse=True))
    + r")(?![A-Za-z0-9+#])",
    re.I,
)

EXPERIENCE_PATTERN = re.compile(
    r"\b(?:\d+\+?\s*(?:years?|yrs?)|experience\s+(?:with|in|using|building|developing)|"
    r"proven\s+(?:experience|track record)|background\s+in)\b",
    re.I,
)
EDUCATION_PATTERN = re.compile(
    r"\b(?:b\.?\s?tech|B\.E\.?|bachelor'?s?|master'?s?|ph\.?d\.?|doctorate|degree|diploma|graduate|university)\b",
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
    r"retirement|pension|(?:annual|signing|performance) bonus|stock options?|equity|relocation|work[- ]life|flexible working|"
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
        "what you bring", "must have", "must-have", "skills", "technical skills", "minimum qualifications",
        "key skills", "what you need", "essential skills", "must haves",
    ),
    "preferred": (
        "preferred qualifications", "preferred skills", "preferred", "nice to have",
        "bonus qualifications", "bonus", "nice-to-have", "desirable skills", "good to have",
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
ROLE_TITLE = re.compile(
    r"^(?:(?:role|job title|position)\s*:\s*)?[\w .+#/-]{0,70}"
    r"\b(?:engineer|analyst|developer|intern|designer|manager|scientist|consultant|specialist)$", re.I
)


def _clean_jd_text(text):
    text = html.unescape(text or "").replace("’", "'")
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
        line = re.sub(r"^\s*(?:[-*•●▪◦–—]|\d+[.)])\s*", "", line).strip()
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


def technologies(text):
    result = []
    for match in TECH_PATTERN.finditer(text):
        word = match.group()
        # Avoid ordinary uses of "go" and grade labels in running prose.
        if word in {"go", "c"} and len(text.split()) > 2:
            continue
        name = CANONICAL[word.casefold()]
        if name not in result:
            result.append(name)
    return result


def _items(text, section):
    """Split skill inventories. Keep 'or' alternatives and actual sentences together."""
    parts = re.split(r"\s*(?:[,;|]|\s+and\s+|\s+&\s+)\s*", text.rstrip("."), flags=re.I)
    parts = [re.sub(r"^and\s+", "", part.strip(), flags=re.I) for part in parts if part.strip()]
    is_list = len(parts) > 1 and all(
        len(part.split()) <= 4 and not RESPONSIBILITY_VERB_PATTERN.search(part)
        for part in parts
    )
    if (is_list and not re.search(r"\b(?:or|years?|experience|degree|must)\b", text, re.I)
            and (section in {"required", "preferred"} or all(technologies(p) for p in parts))):
        return parts
    return [text]


def _title(text):
    short = re.sub(r"^(?:required|preferred|must have)\s*:?\s+", "", text, flags=re.I)
    short = short.rstrip(". ")
    return short if len(short) <= 78 else short[:76].rsplit(" ", 1)[0] + "…"


def parse_job_description(jd_text):
    context = {"company_information": [], "benefits": [], "general_descriptions": []}
    found = {}
    section = "general"
    lines = _split_sentences(_clean_jd_text(jd_text))
    for index, raw in enumerate(lines):
        if index == 0 and len(lines) > 1 and ROLE_TITLE.fullmatch(raw.strip("# []*")):
            context["general_descriptions"].append(raw)
            continue
        heading = _heading_section(raw)
        if heading:
            section = heading
            continue
        heading, text = _split_header_content(raw)
        if heading:
            section = heading
        if not text:
            continue
        if section == "general_context" or OPPORTUNITY_PATTERN.search(text):
            context["general_descriptions"].append(text)
            continue
        if section == "company" or COMPANY_PATTERN.search(text):
            context["company_information"].append(text)
            continue
        if section == "benefits" or BENEFIT_PATTERN.search(text):
            context["benefits"].append(text)
            continue
        # Do not carry an inline preference into the following bullet.
        category = section if section in {"required", "preferred"} else "unknown"
        if re.search(r"\b(?:preferred|nice to have|a plus|bonus|optional)\b", text, re.I):
            category = "preferred"
        elif re.search(r"\b(?:required|must|mandatory)\b", text, re.I):
            category = "required"

        for detail in _items(text, section):
            if not re.search(r"[^\W\d_]", detail):
                continue
            kind = _classify_kind(detail, section)
            if not kind and category != "unknown":
                kind = "skill"
            if not kind or (
                section == "general" and category == "unknown" and kind == "responsibility"
                and not technologies(detail)
                and not re.search(r"\b(?:customer|system|software|service|application|platform|API)\w*\b", detail, re.I)
            ):
                context["general_descriptions"].append(detail)
                continue
            key = detail.rstrip(". ").casefold()
            if key in found:
                if category == "required":
                    found[key]["category"] = category
                continue
            found[key] = {
                "requirement_id": f"req-{len(found) + 1}",
                "requirement": _title(detail), "detail": detail,
                "kind": kind, "category": category, "status": "uncertain",
                "evidence": [], "citation_ids": [], "explanation": "",
            }
    return {"requirements": list(found.values()), "context_sections": context}


def extract_requirements(jd_text):
    return parse_job_description(jd_text)["requirements"]
