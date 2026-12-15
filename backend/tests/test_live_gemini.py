import os
import pytest


@pytest.mark.skipif(os.getenv("HIRELENS_LIVE_TEST") != "1", reason="Live provider test is opt-in")
def test_live_gemini_smoke():
    from services.llm import LLMService
    from services.analysis import analyze_documents, parse_job_description

    resume = "Built backend services in Python and documented REST API behavior."
    jd = "Required skills: Python backend development experience."
    requirements = parse_job_description(jd)["requirements"]
    chunk = {
        "id": "live-resume-evidence",
        "text": resume,
        "filename": "synthetic-resume.txt",
        "section": "Experience",
        "document_type": "resume",
    }
    response = analyze_documents(
        resume,
        jd,
        [chunk],
        [],
        [chunk],
        LLMService(),
        "live-test-analysis",
        {requirements[0]["requirement_id"]: [chunk]},
    )
    assert response["analysis_mode"] == "gemini"
    assert response["model"]
    assert response["requirements"][0]["citation_ids"] == ["live-resume-evidence"]
