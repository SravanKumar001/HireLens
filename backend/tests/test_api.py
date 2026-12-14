from pathlib import Path

import pytest
import pymupdf
from fastapi.testclient import TestClient
from main import app, get_current_user
from services.llm import LLMService
from schemas.models import (
    AIAnalysisOutput,
    AIEvidenceQuote,
    AIInterviewQuestion,
    AIInterviewQuestions,
    AIRequirementDecision,
    AIResumeBulletImprovement,
    AIResumeBulletImprovements,
)


client = TestClient(app)


@pytest.fixture(autouse=True)
def authenticated_api():
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "test-user",
        "email": "test@example.com",
        "display_name": "Test User",
    }
    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_settings_status():
    response = client.get("/api/settings/status")
    assert response.status_code == 200
    assert "gemini_configured" in response.json()


def test_upload_rejects_extension():
    response = client.post("/api/documents/upload", files={"file": ("malware.exe", b"x")})
    assert response.status_code == 400


def test_upload_rejects_fake_pdf():
    response = client.post("/api/documents/upload", files={"file": ("resume.pdf", b"not a pdf")})
    assert response.status_code == 400


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("malformed.pdf", b"%PDF-1.7\nnot a valid PDF"),
        ("malformed.docx", b"PKnot a valid DOCX archive"),
    ],
)
def test_upload_reports_parser_errors_and_removes_invalid_files(
    filename, content, tmp_path, monkeypatch
):
    monkeypatch.setattr("main.UPLOAD_DIR", tmp_path)

    response = client.post(
        "/api/documents/upload",
        data={"document_type": "resume"},
        files={"file": (filename, content)},
    )

    assert response.status_code == 400
    assert "could not be read" in response.json()["detail"].lower()
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_oversized_file_before_writing_it(tmp_path, monkeypatch):
    monkeypatch.setattr("main.UPLOAD_DIR", tmp_path)
    monkeypatch.setattr("main.MAX_FILE_SIZE", 4)

    response = client.post(
        "/api/documents/upload",
        files={"file": ("resume.txt", b"12345")},
    )

    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_empty_pdf_and_removes_temporary_file(tmp_path, monkeypatch):
    monkeypatch.setattr("main.UPLOAD_DIR", tmp_path)
    pdf_path = tmp_path / "blank.pdf"
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(pdf_path)
    pdf.close()

    response = client.post(
        "/api/documents/upload",
        files={"file": ("blank.pdf", pdf_path.read_bytes())},
    )

    assert response.status_code == 422
    assert list(Path(tmp_path).glob("*.pdf")) == [pdf_path]
    assert len(list(tmp_path.iterdir())) == 1


def test_unconfigured_gemini_saves_an_explicit_local_report(monkeypatch):
    class FakeRetrievalStore:
        deleted = False

        def index_document(self, _analysis_id, _chunks):
            pass

        def retrieve_for_query(self, *_args, **_kwargs):
            return []

        def delete_analysis(self, _analysis_id):
            self.deleted = True

    monkeypatch.setattr('main.create_analysis', lambda *_: None)
    retrieval = FakeRetrievalStore()
    monkeypatch.setattr("main.retrieval_store", retrieval)
    monkeypatch.setattr("main.llm_service", LLMService(api_key=""))

    response = client.post(
        "/api/analyses",
        json={
            "mode": "gemini",
            "resume_text": "Backend engineer with Java experience.",
            "jd_text": "Required skills: Java experience.",
        },
    )

    assert response.status_code == 200
    assert response.json()["analysis_mode"] == "local"
    assert "not configured" in response.json()["notice"]
    assert response.json()["requirements"][0]["status"] == "supported"
    assert not retrieval.deleted


def test_analysis_api_returns_validated_ai_report(monkeypatch):
    class FakeRetrievalStore:
        def index_document(self, _analysis_id, chunks):
            self.chunk = chunks[0]

        def retrieve_batch(self, analysis_id, requirements):
            return {item["requirement_id"]: [self.chunk] for item in requirements}

    class FakeLLM:
        model = "mock-model"

        def generate_analysis(self, requirements, evidence_by_requirement):
            item = requirements[0]
            chunk = evidence_by_requirement[item["requirement_id"]][0]
            quote = chunk["text"][:60]
            return AIAnalysisOutput(
                role_title="Backend Engineer",
                executive_summary="The resume documents Python backend work.",
                summary_evidence=[
                    AIEvidenceQuote(citation_id=chunk["id"], quote=quote)
                ],
                requirements=[
                    AIRequirementDecision(
                        requirement_id=item["requirement_id"],
                        status="supported",
                        explanation="Python backend experience is documented.",
                        evidence=[AIEvidenceQuote(citation_id=chunk["id"], quote=quote)],
                    )
                ],
                strengths=[],
                transferable_skills=[],
                recommendations=[],
            )

    monkeypatch.setattr("main.retrieval_store", FakeRetrievalStore())
    monkeypatch.setattr("main.llm_service", FakeLLM())
    monkeypatch.setattr("main.create_analysis", lambda *_args, **_kwargs: None)

    response = client.post(
        "/api/analyses",
        json={
            "mode": "gemini",
            "resume_text": "Built backend services with Python.",
            "jd_text": "Required skills: Python experience.",
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["analysis_mode"] == "gemini"
    assert result["model"] == "mock-model"
    assert result["requirements"][0]["status"] == "supported"
    assert result["executive_summary_evidence"][0]["citation_id"]


def test_resume_bullet_improvements_api_uses_saved_source_and_validates_output(monkeypatch):
    original = "Built a Python reporting service that processes 120 daily requests for the finance team."
    requirement = {
        "requirement_id": "python-services",
        "requirement": "Python backend services",
        "status": "partial",
        "evidence": [original],
        "evidence_sources": [{"quote": original}],
    }

    class FakeLLM:
        model = "mock-model"

        def generate_bullet_improvements(self, bullets, requirements):
            assert bullets == [original]
            assert requirements == [requirement]
            return AIResumeBulletImprovements(improvements=[
                AIResumeBulletImprovement(
                    original_bullet=original,
                    suggested_bullet=(
                        "Built a Python reporting service for finance, "
                        "processing 120 daily requests."
                    ),
                    explanation="Clarifies the service and preserves its documented scale.",
                    related_requirement_id="python-services",
                    priority="high",
                    facts_to_verify=["Confirm the 120-request volume is still accurate."],
                )
            ])

    monkeypatch.setattr("main.get_analysis", lambda _analysis_id, _user_id: {"requirements": [requirement]})
    monkeypatch.setattr(
        "main.get_analysis_payload",
        lambda _analysis_id, _user_id: {"resume_text": f"- {original}"},
    )
    monkeypatch.setattr("main.llm_service", FakeLLM())

    response = client.post("/api/analyses/analysis-1/improvements")

    assert response.status_code == 200
    improvement = response.json()["improvements"][0]
    assert improvement["original_bullet"] == original
    assert improvement["related_requirement"] == "Python backend services"
    assert improvement["facts_to_verify"] == [
        "Confirm the 120-request volume is still accurate."
    ]


def test_resume_bullet_improvements_api_reports_missing_gemini_configuration(monkeypatch):
    requirement = {
        "requirement_id": "python-services",
        "requirement": "Python backend services",
        "status": "partial",
        "evidence": ["Built backend services with Python."],
    }
    monkeypatch.setattr("main.get_analysis", lambda _analysis_id, _user_id: {"requirements": [requirement]})
    monkeypatch.setattr(
        "main.get_analysis_payload",
        lambda _analysis_id, _user_id: {
            "resume_text": (
                "- Built Python backend services that support internal business reporting."
            )
        },
    )
    monkeypatch.setattr("main.llm_service", LLMService(api_key=""))

    response = client.post("/api/analyses/analysis-1/improvements")

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_interview_questions_api_returns_structured_evidence_linked_questions(monkeypatch):
    requirements = [
        {
            "requirement_id": "python-services",
            "requirement": "Python backend services",
            "detail": "Build backend services using Python.",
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

    class FakeLLM:
        def generate_interview_questions(self, ai_requirements, evidence):
            assert {item["requirement_id"] for item in ai_requirements} == {
                "python-services", "kubernetes"
            }
            assert [item["citation_id"] for item in evidence] == ["resume-python"]
            return AIInterviewQuestions(questions=[
                AIInterviewQuestion(
                    question="How would you design a maintainable Python service for this role?",
                    category="technical",
                    difficulty="medium",
                    related_requirement_id="python-services",
                    why_it_matters="Assesses role-specific backend design judgment.",
                    suggested_answer_structure=["Clarify workload", "Explain the design"],
                    key_technical_concepts=["API boundaries"],
                    evidence_ids=["resume-python"],
                ),
                AIInterviewQuestion(
                    question="Describe a project where you built backend services with Python.",
                    category="behavioral",
                    difficulty="medium",
                    related_requirement_id="python-services",
                    why_it_matters="Connects a documented project to the role requirement.",
                    suggested_answer_structure=["Set context", "Explain actions", "Share outcome"],
                    key_technical_concepts=[],
                    evidence_ids=["resume-python"],
                ),
                AIInterviewQuestion(
                    question="What would you evaluate before operating Kubernetes workloads?",
                    category="technical",
                    difficulty="hard",
                    related_requirement_id="kubernetes",
                    why_it_matters="Practices a preferred responsibility without assuming experience.",
                    suggested_answer_structure=["Identify constraints", "Compare rollout options"],
                    key_technical_concepts=["Workload health", "Deployment strategy"],
                    evidence_ids=[],
                ),
            ])

    monkeypatch.setattr("main.get_analysis", lambda _analysis_id, _user_id: {"requirements": requirements})
    monkeypatch.setattr("main.llm_service", FakeLLM())

    response = client.post("/api/analyses/analysis-1/interview-questions")

    assert response.status_code == 200
    questions = response.json()["interview_questions"]
    assert [item["category"] for item in questions] == [
        "technical", "behavioral", "technical"
    ]
    assert questions[0]["related_requirement"] == "Python backend services"
    assert questions[0]["evidence"][0]["citation_id"] == "resume-python"
    assert questions[2]["requirement_status"] == "not_found"
    assert questions[2]["evidence"] == []


def test_interview_questions_api_reports_missing_gemini_configuration(monkeypatch):
    monkeypatch.setattr(
        "main.get_analysis",
        lambda _analysis_id, _user_id: {"requirements": [{
            "requirement_id": "python-services",
            "requirement": "Python backend services",
            "status": "not_found",
            "evidence_sources": [],
        }]},
    )
    monkeypatch.setattr("main.llm_service", LLMService(api_key=""))

    response = client.post("/api/analyses/analysis-1/interview-questions")

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]
