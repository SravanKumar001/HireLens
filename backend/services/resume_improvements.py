import html
import re
from hashlib import sha256

from services.analysis import TECH_PATTERN
from services.llm import AIOutputError


ACTION_VERB_PATTERN = re.compile(
    r"^(?:achieved|added|automated|built|created|decreased|delivered|designed|"
    r"developed|enabled|established|implemented|improved|increased|led|launched|"
    r"managed|migrated|optimized|organised|organized|reduced|refactored|"
    r"shipped|streamlined|supported|tested|wrote|maintained|deployed|"
    r"configured|integrated|resolved|secured|scaled|collaborated|"
    r"responsible for|contributed to|worked on)\b",
    re.I,
)
BULLET_PREFIX = re.compile(r"^\s*[-*•▪◦]\s*")
NUMBER_PATTERN = re.compile(r"(?<!\w)\d+(?:[,.]\d+)?%?(?!\w)")
CLAIM_PATTERN = re.compile(
    r"\b(?:achiev\w*|accelerat\w*|architect\w*|autom\w*|boost\w*|build\w*|"
    r"built|collaborat\w*|configur\w*|coordinat\w*|creat\w*|decreas\w*|"
    r"deliver\w*|deploy\w*|design\w*|develop\w*|driv\w*|enhanc\w*|establish\w*|"
    r"generat\w*|grew|grow\w*|implement\w*|increas\w*|integrat\w*|improv\w*|"
    r"launch\w*|lead|leads|led|maintain\w*|manag\w*|migrat\w*|monitor\w*|"
    r"operat\w*|optim\w*|own\w*|rais\w*|reduc\w*|refactor\w*|resolv\w*|"
    r"run|ran|sav\w*|scal\w*|secur\w*|ship\w*|streamlin\w*|support\w*|"
    r"test\w*|troubleshoot\w*|wrote|write\w*|successfully|efficiently|"
    r"reliab\w*)\b",
    re.I,
)


def _normalized(text):
    return " ".join(html.unescape(text or "").split())


def extract_resume_bullets(resume_text, limit=80):
    candidates = []
    seen = set()
    for raw_line in re.split(r"[\r\n]+|(?=[•▪◦])", resume_text or ""):
        line = _normalized(BULLET_PREFIX.sub("", raw_line))
        if not 35 <= len(line) <= 600:
            continue
        if not BULLET_PREFIX.match(raw_line) and not ACTION_VERB_PATTERN.match(line):
            continue
        normalized = line.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        candidates.append(line)
        if len(candidates) >= limit:
            break
    return candidates


def requirements_with_evidence(requirements):
    return [
        item for item in requirements
        if item.get("status") in {"supported", "partial"}
        and (item.get("evidence_sources") or item.get("evidence"))
    ]


def generate_resume_bullet_improvements(resume_text, requirements, llm):
    bullets = extract_resume_bullets(resume_text)
    eligible_requirements = requirements_with_evidence(requirements)
    if not bullets or not eligible_requirements:
        return []

    generated = llm.generate_bullet_improvements(bullets, eligible_requirements)
    candidates_by_text = {_normalized(item).casefold(): item for item in bullets}
    requirements_by_id = {
        item["requirement_id"]: item for item in eligible_requirements
    }
    seen = set()
    improvements = []
    for item in generated.improvements:
        original = candidates_by_text.get(_normalized(item.original_bullet).casefold())
        requirement = requirements_by_id.get(item.related_requirement_id)
        if original is None or requirement is None:
            raise AIOutputError()

        original_normalized = _normalized(original)
        suggested_normalized = _normalized(item.suggested_bullet)
        if original_normalized.casefold() == suggested_normalized.casefold():
            continue
        original_numbers = set(NUMBER_PATTERN.findall(original_normalized))
        suggested_numbers = set(NUMBER_PATTERN.findall(suggested_normalized))
        if not suggested_numbers.issubset(original_numbers):
            raise AIOutputError()
        original_claims = {
            match.group(0).casefold() for match in CLAIM_PATTERN.finditer(original_normalized)
        }
        suggested_claims = {
            match.group(0).casefold() for match in CLAIM_PATTERN.finditer(suggested_normalized)
        }
        if not suggested_claims.issubset(original_claims):
            raise AIOutputError()
        original_technologies = {
            match.group(0).casefold() for match in TECH_PATTERN.finditer(original_normalized)
        }
        suggested_technologies = {
            match.group(0).casefold() for match in TECH_PATTERN.finditer(suggested_normalized)
        }
        if not suggested_technologies.issubset(original_technologies):
            raise AIOutputError()

        unique_key = (original_normalized.casefold(), item.related_requirement_id)
        if unique_key in seen:
            continue
        seen.add(unique_key)
        improvement_id = sha256(
            f"{item.related_requirement_id}:{original_normalized}".encode("utf-8")
        ).hexdigest()[:16]
        improvements.append({
            "id": improvement_id,
            "original_bullet": original,
            "suggested_bullet": item.suggested_bullet,
            "explanation": item.explanation,
            "related_requirement_id": item.related_requirement_id,
            "related_requirement": requirement["requirement"],
            "priority": item.priority,
            "facts_to_verify": item.facts_to_verify,
        })
    return improvements
