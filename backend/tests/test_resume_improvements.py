import pytest

from database import db
from schemas.models import (
    AIResumeBulletImprovement,
    AIResumeBulletImprovements,
)
from services.llm import AIOutputError
from services.resume_improvements import (
    extract_resume_bullets,
    generate_resume_bullet_improvements,
)


ORIGINAL = (
    "Built a Python reporting service that processes 120 daily requests for the finance team."
)
REQUIREMENT = {
    "requirement_id": "python-services",
    "requirement": "Python backend services",
    "status": "partial",
    "evidence": [ORIGINAL],
    "evidence_sources": [{"quote": ORIGINAL}],
}


class StubLLM:
    def __init__(self, generated):
        self.generated = generated
        self.bullets = None
        self.requirements = None

    def generate_bullet_improvements(self, bullets, requirements):
        self.bullets = bullets
        self.requirements = requirements
        return self.generated


def generated_bullet(
    original=ORIGINAL,
    suggested="Built a Python reporting service for finance, processing 120 daily requests.",
    requirement_id="python-services",
):
    return AIResumeBulletImprovements(improvements=[
        AIResumeBulletImprovement(
            original_bullet=original,
            suggested_bullet=suggested,
            explanation="Moves the implementation and verified scale into a concise statement.",
            related_requirement_id=requirement_id,
            priority="medium",
            facts_to_verify=[],
        )
    ])


def test_extract_resume_bullets_uses_explicit_and_action_led_lines():
    bullets = extract_resume_bullets(
        "Experience\n"
        f"- {ORIGINAL}\n"
        "Developed REST APIs and integrated Python services for internal teams.\n"
        "Education\n"
        "Bachelor of Science in Engineering."
    )

    assert bullets == [
        ORIGINAL,
        "Developed REST APIs and integrated Python services for internal teams.",
    ]


def test_bullet_suggestions_are_tied_to_exact_source_and_supported_requirements():
    llm = StubLLM(generated_bullet())
    result = generate_resume_bullet_improvements(ORIGINAL, [REQUIREMENT], llm)

    assert llm.bullets == [ORIGINAL]
    assert llm.requirements == [REQUIREMENT]
    assert result[0]["original_bullet"] == ORIGINAL
    assert result[0]["related_requirement"] == "Python backend services"
    assert result[0]["priority"] == "medium"


@pytest.mark.parametrize(
    "suggested",
    [
        "Built a Python reporting service processing 500 daily requests.",
        "Built a FastAPI reporting service processing 120 daily requests.",
        "Improved reporting performance with a Python service processing 120 daily requests.",
    ],
)
def test_bullet_suggestions_reject_fabricated_numbers_technologies_and_outcomes(suggested):
    llm = StubLLM(generated_bullet(suggested=suggested))

    with pytest.raises(AIOutputError):
        generate_resume_bullet_improvements(ORIGINAL, [REQUIREMENT], llm)


def test_bullet_suggestions_reject_unknown_original_or_requirement():
    llm = StubLLM(generated_bullet(
        original="Led a team of 12 engineers to deliver a cloud migration project.",
    ))
    with pytest.raises(AIOutputError):
        generate_resume_bullet_improvements(ORIGINAL, [REQUIREMENT], llm)

    llm = StubLLM(generated_bullet(requirement_id="not-a-requirement"))
    with pytest.raises(AIOutputError):
        generate_resume_bullet_improvements(ORIGINAL, [REQUIREMENT], llm)


def test_no_evidence_or_no_bullets_never_calls_the_llm():
    llm = StubLLM(generated_bullet())
    unsupported = {**REQUIREMENT, "status": "not_found", "evidence": [], "evidence_sources": []}

    assert generate_resume_bullet_improvements(ORIGINAL, [unsupported], llm) == []
    assert generate_resume_bullet_improvements("A short resume.", [REQUIREMENT], llm) == []
    assert llm.bullets is None


def test_analysis_payload_can_be_loaded_for_improvement_generation(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.sqlite")
    db.create_user("user-1", "test@example.com", "Test User", "test-hash")
    payload = {"resume_text": ORIGINAL}
    db.create_analysis("analysis-1", payload, {"role_title": "Backend engineer"}, "user-1")

    assert db.get_analysis_payload("analysis-1", "user-1") == payload
