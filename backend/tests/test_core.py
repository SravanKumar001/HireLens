import pymupdf
from docx import Document
from services.extraction import extract_document
from services.chunking import chunk_document
from services.scoring import evidence_coverage
from services.analysis import extract_requirements, match_requirements


def test_pdf_extraction(tmp_path):
    path = tmp_path / "resume.pdf"
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Python Developer with React experience")
    pdf.save(path)
    pdf.close()
    result = extract_document(str(path), ".pdf")
    assert "Python Developer" in result["text"]
    assert result["metadata"]["pages"][0]["page"] == 1


def test_docx_extraction(tmp_path):
    path = tmp_path / "resume.docx"
    doc = Document()
    doc.add_heading("Experience", level=1)
    doc.add_paragraph("Built REST APIs with FastAPI.")
    doc.save(path)
    result = extract_document(str(path), ".docx")
    assert "FastAPI" in result["text"]


def test_empty_pdf(tmp_path):
    path = tmp_path / "blank.pdf"
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(path)
    result = extract_document(str(path), ".pdf")
    assert result["text"] == ""


def test_chunking_overlap_and_stable_ids():
    chunks = chunk_document("A" * 900, "resume", "resume.pdf")
    assert len(chunks) >= 2
    assert len({chunk["id"] for chunk in chunks}) == len(chunks)
    assert chunks[0]["document_type"] == "resume"


def test_scoring():
    requirements = [
        {"status": "supported"},
        {"status": "partial"},
        {"status": "not_found"},
        {"status": "uncertain"},
    ]
    result = evidence_coverage(requirements)
    assert result["evidence_coverage"] == 50.0
    assert result["evaluated_requirements"] == 3
    assert result["uncertain_requirements"] == 1


def test_requirement_parser_ignores_job_description_headings():
    jd = """
    [Job Description]
    [Business Overview]
    Required: Build and operate cloud microservices using Java.
    Preferred: Experience with Kubernetes and Docker.
    [Career prospective]
    """
    requirements = extract_requirements(jd)
    texts = [item["requirement"].lower() for item in requirements]
    assert not any(text in {"job description", "business overview", "career prospective"} for text in texts)
    assert any("java" in text for text in texts)
    assert next(item for item in requirements if "java" in item["requirement"].lower())["category"] == "required"
    assert next(item for item in requirements if "kubernetes" in item["requirement"].lower())["category"] == "preferred"


def test_matcher_does_not_treat_generic_jd_words_as_support():
    requirements = [{"requirement": "Kubernetes cluster administration", "category": "required", "status": "uncertain"}]
    retrieved = [{"text": "Worked in a team on a web application.", "id": "chunk-1"}]
    matched = match_requirements(requirements, retrieved)
    assert matched[0]["status"] == "not_found"


def test_matcher_normalizes_java_and_microservice_forms():
    requirements = [{"requirement": "Build public cloud microservices using Java.", "category": "required", "status": "uncertain"}]
    retrieved = [{"text": "Backend engineer with Java and microservice development experience.", "id": "chunk-1"}]
    matched = match_requirements(requirements, retrieved)
    assert matched[0]["status"] in {"supported", "partial"}
