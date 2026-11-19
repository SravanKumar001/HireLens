from pathlib import Path

import pytest
import pymupdf
from docx import Document
from fastapi.testclient import TestClient

from database import db
from main import app


@pytest.fixture
def local_database(monkeypatch, tmp_path):
    import main

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "hirelens.sqlite")
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setattr(db, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(main, "UPLOAD_DIR", upload_dir)
    db.init_db()


def register(client, email="owner@example.com", password="correct horse battery"):
    return client.post(
        "/api/auth/register",
        json={
            "display_name": "Workspace Owner",
            "email": email,
            "password": password,
        },
    )


def test_authentication_is_required_for_private_routes(local_database):
    client = TestClient(app)

    assert client.get("/api/auth/status").json() == {
        "setup_complete": False,
        "authenticated": False,
        "user": None,
    }
    assert client.get("/api/analyses").status_code == 401
    assert client.get("/api/resumes").status_code == 401


def test_login_uses_generic_errors_for_unknown_accounts_and_malformed_hashes(local_database):
    client = TestClient(app)
    missing = client.post(
        "/api/auth/login",
        json={"email": "missing@example.com", "password": "not-the-password"},
    )
    user = register(client).json()["user"]
    db.update_password(user["id"], "malformed-password-hash")
    malformed = client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": "not-the-password"},
    )

    assert missing.status_code == malformed.status_code == 401
    assert missing.json() == malformed.json()


def test_first_account_claims_existing_reports_and_their_resume_documents(local_database):
    legacy_payload = {
        "resume_text": "Built internal tools with Python.",
        "resume_filename": "legacy-resume.txt",
        "resume_document_id": "legacy-resume-id",
        "jd_text": "Required: Python.",
    }
    db.create_analysis(
        "legacy-report",
        legacy_payload,
        {"role_title": "Backend Engineer", "evidence_coverage": 75},
        None,
    )
    client = TestClient(app)

    response = register(client)

    assert response.status_code == 201
    assert "httponly" in response.headers["set-cookie"].lower()
    report = client.get("/api/analyses/legacy-report")
    assert report.status_code == 200
    assert report.json()["role_title"] == "Backend Engineer"
    resumes = client.get("/api/resumes")
    assert resumes.status_code == 200
    assert [resume["filename"] for resume in resumes.json()["resumes"]] == ["legacy-resume.txt"]
    with db.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 1


def test_account_data_is_isolated_and_cross_account_ids_are_not_disclosed(local_database):
    first_client = TestClient(app)
    second_client = TestClient(app)
    first_user = register(first_client).json()["user"]
    db.create_analysis(
        "private-report",
        {"resume_text": "Private source", "jd_text": "Private role"},
        {"role_title": "Private Engineer", "evidence_coverage": 50},
        first_user["id"],
    )
    assert register(second_client, "second@example.com").status_code == 201

    assert second_client.get("/api/analyses").json()["analyses"] == []
    assert second_client.get("/api/analyses/private-report").status_code == 404
    assert second_client.patch(
        "/api/analyses/private-report/saved",
        json={"is_saved": False},
    ).status_code == 404
    assert second_client.delete("/api/analyses/private-report").status_code == 404
    assert first_client.get("/api/analyses/private-report").status_code == 200


def test_deleting_a_report_keeps_its_saved_resume(local_database, monkeypatch):
    import main

    client = TestClient(app)
    user = register(client).json()["user"]
    source_path = Path(main.UPLOAD_DIR) / "saved-resume.txt"
    source_path.write_text("Resume source", encoding="utf-8")
    db.create_document({
        "id": "saved-resume",
        "user_id": user["id"],
        "document_type": "resume",
        "filename": "resume.txt",
        "extension": ".txt",
        "extracted_text": "Resume source",
        "metadata": {},
        "storage_path": str(source_path),
    })
    db.create_analysis(
        "saved-report",
        {
            "resume_text": "Resume source",
            "resume_filename": "resume.txt",
            "resume_document_id": "saved-resume",
            "jd_text": "Role source",
        },
        {"role_title": "Engineer", "evidence_coverage": 0},
        user["id"],
    )

    class RetrievalStore:
        def delete_analysis(self, _analysis_id):
            pass

    monkeypatch.setattr(main, "retrieval_store", RetrievalStore())
    response = client.delete("/api/analyses/saved-report")

    assert response.status_code == 200
    assert not db.get_analysis("saved-report", user["id"])
    assert db.get_document("saved-resume", user["id"])
    assert source_path.exists()


def test_saved_search_pdf_and_reanalysis_use_owned_source(local_database, monkeypatch):
    client = TestClient(app)
    user = register(client).json()["user"]
    payload = {
        "resume_text": "Built backend services with Python.",
        "resume_filename": "resume.txt",
        "jd_text": "Required: Python backend services.",
    }
    db.create_analysis(
        "report-1",
        payload,
        {
            "role_title": "Backend Engineer",
            "evidence_coverage": 62,
            "executive_summary": "The resume documents backend development experience.",
            "requirements": [{
                "requirement": "Python backend services",
                "status": "supported",
                "explanation": "The resume documents Python service work.",
                "evidence_sources": [{"quote": "Built backend services with Python."}],
            }],
            "recommendations": [],
        },
        user["id"],
    )

    assert client.get("/api/analyses?search=backend").json()["analyses"][0]["id"] == "report-1"
    assert client.patch(
        "/api/analyses/report-1/saved",
        json={"is_saved": False},
    ).json() == {"is_saved": False}
    assert client.get("/api/analyses?saved_only=true").json()["analyses"] == []

    pdf = client.get("/api/analyses/report-1/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")
    with pymupdf.open(stream=pdf.content, filetype="pdf") as exported:
        pdf_text = exported[0].get_text().replace("\u00a0", " ")
    assert "Backend Engineer" in pdf_text
    assert "not a hiring probability" in pdf_text

    def fake_reanalysis(source, user_id):
        assert source.resume_text == payload["resume_text"]
        assert user_id == user["id"]
        return {"analysis_id": "new-report"}

    monkeypatch.setattr("main._perform_analysis", fake_reanalysis)
    response = client.post("/api/analyses/report-1/reanalyze")
    assert response.status_code == 200
    assert response.json()["analysis_id"] == "new-report"


def test_pdf_export_preserves_cjk_text_when_a_cjk_font_is_configured(monkeypatch):
    import main

    font_path = Path(r"C:\Windows\Fonts\YuGothR.ttc")
    if not font_path.is_file():
        pytest.skip("No test CJK font is installed")
    monkeypatch.setenv("HIRELENS_PDF_FONT_PATH", str(font_path))
    japanese = "".join(chr(code) for code in (0x65E5, 0x672C, 0x8A9E))

    content = main._pdf_report({
        "role_title": "Unicode report",
        "executive_summary": japanese,
        "requirements": [],
        "recommendations": [],
    })

    with pymupdf.open(stream=content, filetype="pdf") as exported:
        extracted = exported[0].get_text()
    assert all(character in extracted for character in japanese)


def test_resume_upload_library_selection_and_removal_are_account_scoped(local_database, monkeypatch, tmp_path):
    import main

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(main, "UPLOAD_DIR", upload_dir)
    client = TestClient(app)
    assert register(client).status_code == 201

    response = client.post(
        "/api/documents/upload",
        data={"document_type": "resume"},
        files={"file": ("resume.txt", b"Built backend services with Python.", "text/plain")},
    )
    assert response.status_code == 200
    document = response.json()
    detail = client.get(f"/api/resumes/{document['document_id']}")
    assert detail.status_code == 200
    assert "Python" in detail.json()["extracted_text"]
    assert "storage_path" not in detail.json()
    assert "user_id" not in detail.json()
    assert len(client.get("/api/resumes?search=resume").json()["resumes"]) == 1
    assert client.get("/api/resumes?search=not-found").json()["resumes"] == []
    stored_file = upload_dir / f"{document['document_id']}.txt"
    assert stored_file.exists()

    other_client = TestClient(app)
    assert register(other_client, "other@example.com").status_code == 201
    assert other_client.get(f"/api/resumes/{document['document_id']}").status_code == 404
    assert client.delete(f"/api/resumes/{document['document_id']}").json() == {"deleted": True}
    assert not stored_file.exists()
    assert client.get("/api/resumes").json()["resumes"] == []


def test_pdf_and_docx_resume_uploads_persist_extracted_content(local_database, monkeypatch, tmp_path):
    import main

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(main, "UPLOAD_DIR", upload_dir)
    client = TestClient(app)
    assert register(client).status_code == 201

    pdf_path = tmp_path / "resume.pdf"
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Built Python services for cloud workloads.")
    pdf.save(pdf_path)
    pdf.close()

    docx_path = tmp_path / "resume.docx"
    docx = Document()
    docx.add_paragraph("Experience")
    table = docx.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Operated Kubernetes workloads."
    docx.save(docx_path)

    uploaded_documents = []
    for path in (pdf_path, docx_path):
        response = client.post(
            "/api/documents/upload",
            data={"document_type": "resume"},
            files={"file": (path.name, path.read_bytes())},
        )
        assert response.status_code == 200
        uploaded_documents.append(response.json())

    assert "Python" in uploaded_documents[0]["text"]
    assert uploaded_documents[0]["metadata"]["pages"][0]["page"] == 1
    assert "Kubernetes" in uploaded_documents[1]["text"]
    assert len(client.get("/api/resumes").json()["resumes"]) == 2
    assert all(
        (upload_dir / f"{document['document_id']}{Path(document['filename']).suffix}").exists()
        for document in uploaded_documents
    )


def test_profile_password_logout_and_account_deletion(local_database, monkeypatch):
    import main

    client = TestClient(app)
    assert register(client).status_code == 201
    profile = client.patch(
        "/api/auth/profile",
        json={"display_name": "Updated Name", "email": "updated@example.com"},
    )
    assert profile.status_code == 200
    assert profile.json()["user"]["email"] == "updated@example.com"

    changed = client.put(
        "/api/auth/password",
        json={
            "current_password": "correct horse battery",
            "new_password": "a different password with length",
        },
    )
    assert changed.status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/analyses").status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"email": "updated@example.com", "password": "a different password with length"},
    ).status_code == 200

    user = db.get_user_by_email("updated@example.com")
    db.create_analysis(
        "account-report",
        {"resume_text": "source", "jd_text": "role"},
        {"role_title": "Engineer", "evidence_coverage": 0},
        user["id"],
    )
    saved_file = Path(main.UPLOAD_DIR) / "account-resume.txt"
    saved_file.write_text("Private resume", encoding="utf-8")
    db.create_document({
        "id": "account-resume",
        "user_id": user["id"],
        "document_type": "resume",
        "filename": "account-resume.txt",
        "extension": ".txt",
        "extracted_text": "Private resume",
        "metadata": {},
        "storage_path": str(saved_file),
    })

    class RetrievalStore:
        def __init__(self):
            self.deleted = []

        def delete_analysis(self, analysis_id):
            self.deleted.append(analysis_id)

    retrieval = RetrievalStore()
    monkeypatch.setattr(main, "retrieval_store", retrieval)
    response = client.request(
        "DELETE",
        "/api/auth/account",
        json={"password": "a different password with length"},
    )
    assert response.status_code == 200
    assert retrieval.deleted == ["account-report"]
    assert db.user_count() == 0
    assert db.get_analysis("account-report", user["id"]) is None
    assert not saved_file.exists()
