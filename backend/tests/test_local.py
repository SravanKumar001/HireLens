import pytest
import pymupdf
from fastapi.testclient import TestClient

import main
from services.llm import AIProviderError
from services.matching import assess_quote
from services.requirements import extract_requirements
from services.scoring import evidence_coverage


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main.db, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(main.db, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(main, "CHROMA_DIR", tmp_path / "chroma")
    monkeypatch.setattr(main, "retrieval_store", None)
    with TestClient(main.app) as browser:
        assert browser.post("/api/auth/register", json={
            "email": "test@example.com", "display_name": "Test", "password": "example-password"
        }).status_code == 201
        yield browser


def test_headings_short_lists_and_domains():
    criteria = extract_requirements(
        "Required skills\n- Python\n• SQL\n* Git\nC++\nC#\n"
        "Preferred skills:\nDocker\nSplunk, SIEM, Incident response\nBenefits:\nJava training"
    )
    assert [c["detail"] for c in criteria] == [
        "Python", "SQL", "Git", "C++", "C#", "Docker", "Splunk", "SIEM", "Incident response"
    ]
    assert [c["category"] for c in criteria] == ["required"] * 5 + ["preferred"] * 4


def test_preference_does_not_leak_and_or_is_one_criterion():
    criteria = extract_requirements("Requirements:\nJava or Kotlin\nDocker is preferred.\nSQL")
    assert [r["category"] for r in criteria] == ["required", "preferred", "required"]


@pytest.mark.parametrize("title", ["Python developer", "SOC Analyst", "Role: Machine Learning Engineer"])
def test_role_is_not_an_extra_skill(title):
    criteria = extract_requirements(title + "\nRequirements:\nPython\nGit")
    assert [r["detail"] for r in criteria] == ["Python", "Git"]


def test_uncertain_is_counted_in_the_denominator():
    items = [{"status": "supported"}] + [{"status": "uncertain"}] * 9
    assert evidence_coverage(items)["evidence_coverage"] == 10
    assert evidence_coverage([])["evidence_coverage"] is None


@pytest.mark.parametrize("requirement,passage,expected", [
    ("Kubernetes", "I built a Python web app.", "not_found"),
    ("Kubernetes", "Managed K8s clusters.", "supported"),
    ("Docker", "I have no Docker experience.", "uncertain"),
    ("3 years of Java", "I used Java for 2 years.", "partial"),
    ("Java", "Developed JavaScript tools.", "not_found"),
    ("C", "Programmed in C++.", "not_found"),
    ("Machine learning", "Built machine learning models in Python.", "supported"),
    ("Python", "Built machine learning models in Python.", "supported"),
    ("Python", "Learning Python.", "uncertain"),
])
def test_relevance(requirement, passage, expected):
    assert assess_quote(requirement, passage) == expected


def test_local_report_from_pdf_through_deletion(client, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Offline analysis must not use Gemini or the vector store")

    monkeypatch.setattr(main.llm_service, "generate_analysis", unexpected)
    monkeypatch.setattr(main, "_store", unexpected)
    jd = "Backend Engineer\nRequired skills:\nPython, SQL, Java\nPreferred:\nDocker"
    assert len(client.post("/api/requirements/preview", json={"jd_text": jd}).json()["requirements"]) == 4
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Built Python tools in order to automate SQL reporting")
        res = client.post("/api/documents/upload", files={"file": ("demo.pdf", doc.tobytes())}).json()
    response = client.post("/api/analyses", json={
        "resume_text": res["text"], "resume_document_id": res["document_id"], "jd_text": jd,
    })
    assert response.status_code == 200
    report = response.json()
    assert report["role_title"] == "Backend Engineer"
    assert report["analysis_mode"] == "local"
    assert report["evidence_coverage"] == 50
    url = "/api/analyses/" + report["analysis_id"]
    source = report["requirements"][0]["evidence_sources"][0]
    assert source["page"] == 1
    assert source["quote"] in client.get(url + "/evidence/" + source["citation_id"]).json()["text"]
    assert client.get(url).json()["evidence_coverage"] == 50
    assert client.get(url + "/pdf").content.startswith(b"%PDF")
    assert client.post(url + "/interview-questions").json()["interview_questions"]
    assert client.post(url + "/improvements").json()["improvements"]
    assert client.post(url + "/reanalyze").json()["analysis_mode"] == "local"
    assert client.delete(url).status_code == 200
    assert client.get(url).status_code == 404


def test_bad_jd_is_not_saved_as_zero(client):
    result = client.post("/api/analyses", json={"resume_text": "Python", "jd_text": "Benefits:\nFree lunch"})
    assert result.status_code == 422
    assert client.get("/api/analyses").json()["analyses"] == []


def test_service_error_falls_back_without_changing_history(client, monkeypatch):
    class Offline:
        api_key = "test"

        def generate_analysis(self, *args):
            raise AIProviderError("Provider unavailable.")

    def missing_model():
        raise OSError("Missing model")

    monkeypatch.setattr(main, "llm_service", Offline())
    monkeypatch.setattr(main, "_store", missing_model)
    response = client.post("/api/analyses", json={
        "mode": "gemini", "resume_text": "Built Python apps", "jd_text": "Required: Python"
    })
    report = response.json()
    assert report["analysis_mode"] == "local"
    assert "Provider unavailable." in report["notice"]
    assert report["evidence_coverage"] == 100
    assert len(client.get("/api/analyses").json()["analyses"]) == 1
    assert client.get("/api/analyses").json()["analyses"][0]["mode"] == "local"


def test_unavailable_vector_index_is_discarded(client, monkeypatch):
    class BrokenIndex:
        def index_document(self, analysis_id, chunks):
            self.id = analysis_id

        def retrieve_batch(self, analysis_id, requirements):
            raise RuntimeError("Unavailable")

        def delete_analysis(self, analysis_id):
            self.removed = analysis_id

    class Offline:
        api_key = "test"

        def generate_analysis(self, requirements, passages):
            assert passages["req-1"][0]["text"] == "Built Python apps"
            raise AIProviderError()

    index = BrokenIndex()
    monkeypatch.setattr(main, "retrieval_store", index)
    monkeypatch.setattr(main, "llm_service", Offline())
    report = client.post("/api/analyses", json={
        "mode": "gemini", "resume_text": "Built Python apps", "jd_text": "Required: Python"
    }).json()
    assert index.id == index.removed == report["analysis_id"]
    assert report["retrieval_method"] == "keywords"
    assert report["analysis_mode"] == "local"
