from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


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
