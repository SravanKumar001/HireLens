"""Small, explainable local matcher. All excerpts come directly from resume chunks."""
import re

from services.requirements import TECH_PATTERN, technologies


FILLER = set("""
a an the in on and or of at to from for with as by we is be are your our you will
have has must should using use used experience working work worked knowledge skills
skill ability strong understanding team familiarity familiar required preferred
proficient proficiency proven background good excellent hands years year yrs
development develop developing built build building based relevant plus technical
""".split())
NEGATED = re.compile(
    r"\b(?:no|never|without|lack(?:ing)?|not|haven't|didn't|studying|"
    r"plan(?:ning)? to|want to|currently learning|i am learning|still learning)\b|"
    r"^learning\b", re.I
)
YEARS = re.compile(r"\b(\d+)\+?\s*(?:years?|yrs?)\b", re.I)


def _words(text):
    words = re.findall(r"[a-z][a-z0-9]+", TECH_PATTERN.sub(" ", text).casefold())
    return {word.removesuffix("s") if len(word) > 4 else word for word in words if word not in FILLER}


def _features(text):
    return set(technologies(text)), _words(text)


def _rank(target, passage):
    skills, words = target
    present, other = passage
    if skills and not skills.intersection(present):
        return 0
    return 4 * len(skills & present) + len(words & other)


def rank_documents(requirements, chunks, limit=3):
    """Read each resume passage once, even for jobs with many criteria."""
    passages = [(_features(chunk["text"]), chunk) for chunk in chunks]
    groups = {}
    for item in requirements:
        target = _features(item.get("detail") or item["requirement"])
        ranked = [(_rank(target, features), chunk) for features, chunk in passages]
        ranked.sort(key=lambda pair: -pair[0])
        groups[item["requirement_id"]] = [chunk for score, chunk in ranked if score > 0][:limit]
    return groups


def rank_passages(requirement, chunks, limit=3):
    item = {"requirement_id": "single", **requirement}
    return rank_documents([item], chunks, limit)[item["requirement_id"]]


def assess_quote(detail, quote):
    """Return the strongest status justified by the words in one excerpt."""
    skills, words = _features(detail)
    present, other = _features(quote)
    if not _rank((skills, words), (present, other)):
        return "not_found"
    if NEGATED.search(quote):
        return "uncertain"
    duration = YEARS.search(detail)
    if duration:
        actual = YEARS.search(quote)
        if not actual or int(actual[1]) < int(duration[1]):
            return "partial"
    if skills and not skills.issubset(present) and not re.search(r"\bor\b", detail, re.I):
        return "partial"
    if words and len(words & other) / len(words) < 0.6:
        return "partial" if skills or len(words & other) >= 2 else "uncertain"
    return "supported"


def _excerpts(chunk):
    for line in re.split(r"[\r\n•]+|(?<=[.!?])\s+", chunk["text"]):
        line = line.strip(" \t-")
        for start in range(0, len(line), 340):
            yield line[start:start + 400]


def match_requirements(requirements, retrieved, retrieved_by_requirement=None):
    messages = {
        "supported": "The excerpt contains the requested terms or a recognized equivalent.",
        "partial": "Related terms appear, but the full requirement needs more evidence.",
        "uncertain": "The wording is ambiguous. Check the passage before relying on this match.",
        "not_found": "No matching evidence was found in this resume.",
    }
    priority = {"supported": 3, "partial": 2, "uncertain": 1, "not_found": 0}
    for item in requirements:
        detail = item.get("detail") or item["requirement"]
        chunks = (rank_passages(item, retrieved) if retrieved_by_requirement is None
                  else retrieved_by_requirement.get(item["requirement_id"], []))
        status, sources = "not_found", []
        for chunk in chunks:
            for quote in _excerpts(chunk):
                decision = assess_quote(detail, quote)
                if priority[decision] > priority[status]:
                    status = decision
                    sources = [{
                        "citation_id": chunk["id"], "quote": quote,
                        "filename": chunk.get("filename", ""), "section": chunk.get("section", ""),
                        "page": chunk.get("page"),
                    }]
        item.update({
            "status": status,
            "explanation": messages[status],
            "evidence": [source["quote"] for source in sources],
            "citation_ids": [source["citation_id"] for source in sources],
            "evidence_sources": sources,
        })
    return requirements
