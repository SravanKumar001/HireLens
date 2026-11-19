import pytest

from schemas.models import AIInterviewQuestion, AIInterviewQuestions
from services.interview_preparation import generate_interview_questions
from services.llm import AIOutputError


PROJECT_EXCERPT = (
    "Built backend services with Python and maintained reporting APIs for internal teams."
)
ANALYSIS = {
    "retrieved_evidence": [{
        "id": "resume-python",
        "text": PROJECT_EXCERPT,
    }],
    "requirements": [
        {
            "requirement_id": "python-services",
            "requirement": "Python backend services",
            "detail": "Build and maintain backend services using Python.",
            "kind": "skill",
            "category": "required",
            "status": "supported",
            "evidence_sources": [{
                "citation_id": "resume-python",
                "quote": "Built backend services with Python.",
                "filename": "resume.pdf",
                "section": "Experience",
                "page": 2,
            }],
        },
        {
            "requirement_id": "kubernetes",
            "requirement": "Kubernetes operations",
            "detail": "Operate Kubernetes workloads.",
            "kind": "responsibility",
            "category": "preferred",
            "status": "not_found",
            "evidence_sources": [],
        },
    ]
}


def question(
    text,
    category,
    requirement_id="python-services",
    evidence_ids=None,
    concepts=None,
):
    return AIInterviewQuestion(
        question=text,
        category=category,
        difficulty="medium",
        related_requirement_id=requirement_id,
        why_it_matters="Tests practical readiness for the specific role requirement.",
        suggested_answer_structure=["Set the context", "Explain the decision", "Reflect on the result"],
        key_technical_concepts=concepts or (["API boundaries"] if category == "technical" else []),
        evidence_ids=evidence_ids or [],
    )


class StubLLM:
    def __init__(self, output):
        self.output = output
        self.requirements = None
        self.evidence = None

    def generate_interview_questions(self, requirements, resume_evidence):
        self.requirements = requirements
        self.evidence = resume_evidence
        return self.output


def test_interview_questions_use_saved_requirements_and_cited_project_evidence():
    llm = StubLLM(AIInterviewQuestions(questions=[
        question(
            "How would you design a maintainable Python service for this role?",
            "technical",
            evidence_ids=["resume-python"],
        ),
        question(
            "Describe a project where you built backend services with Python.",
            "behavioral",
            evidence_ids=["resume-python"],
        ),
        question(
            "What would you evaluate before operating workloads on Kubernetes?",
            "technical",
            requirement_id="kubernetes",
            concepts=["Workload health", "Deployment strategy"],
        ),
    ]))

    result = generate_interview_questions(ANALYSIS, llm)

    assert [item["category"] for item in result] == ["technical", "behavioral", "technical"]
    assert result[0]["related_requirement"] == "Python backend services"
    assert result[0]["evidence"][0]["quote"] == "Built backend services with Python."
    assert llm.evidence[0]["excerpt"] == PROJECT_EXCERPT
    assert result[2]["requirement_status"] == "not_found"
    assert result[2]["evidence"] == []
    assert {item["requirement_id"] for item in llm.evidence} == {"python-services"}
    assert {item["status"] for item in llm.requirements} == {"supported", "not_found"}


def test_interview_questions_reject_unverified_evidence_and_unqualified_past_experience():
    forged_evidence = StubLLM(AIInterviewQuestions(questions=[
        question("How would you design reliable Python APIs for this role?", "technical", evidence_ids=["fake"]),
        question("Describe a time you led a Kubernetes migration.", "behavioral", requirement_id="kubernetes"),
    ]))
    with pytest.raises(AIOutputError):
        generate_interview_questions(ANALYSIS, forged_evidence)

    assumed_experience = StubLLM(AIInterviewQuestions(questions=[
        question(
            "Describe a project where you operated Kubernetes workloads.",
            "behavioral",
            requirement_id="kubernetes",
        ),
        question("How would you evaluate a Python API design for this role?", "technical", evidence_ids=["resume-python"]),
    ]))
    with pytest.raises(AIOutputError):
        generate_interview_questions(ANALYSIS, assumed_experience)


def test_interview_questions_require_both_categories_and_reject_generic_prompts():
    only_technical = StubLLM(AIInterviewQuestions(questions=[
        question("How would you design reliable Python APIs for this role?", "technical", evidence_ids=["resume-python"]),
        question("How would you maintain Python service availability?", "technical", evidence_ids=["resume-python"]),
    ]))
    with pytest.raises(AIOutputError):
        generate_interview_questions(ANALYSIS, only_technical)

    generic = StubLLM(AIInterviewQuestions(questions=[
        question("Tell me about yourself and your professional background.", "behavioral"),
        question("How would you design a Python service for this role?", "technical", evidence_ids=["resume-python"]),
    ]))
    with pytest.raises(AIOutputError):
        generate_interview_questions(ANALYSIS, generic)


def test_empty_analysis_does_not_call_the_ai():
    llm = StubLLM(None)

    assert generate_interview_questions({"requirements": []}, llm) == []
    assert llm.requirements is None
