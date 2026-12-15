import pytest
import pymupdf
from docx import Document
from services.extraction import extract_document
from services.chunking import chunk_document
from services.scoring import evidence_coverage
from services.analysis import (
    NO_EVIDENCE_SUMMARY,
    analyze_documents,
    extract_requirements,
    match_requirements,
    parse_job_description,
)
from services.llm import AIOutputError
from schemas.models import AIAnalysisOutput, AIEvidenceQuote, AIRequirementDecision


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


def test_docx_extraction_includes_table_content_in_document_order(tmp_path):
    path = tmp_path / "table-resume.docx"
    doc = Document()
    doc.sections[0].header.paragraphs[0].text = "Candidate resume"
    doc.sections[0].footer.paragraphs[0].text = "Contact details"
    doc.add_paragraph("Experience")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Platform Engineer"
    table.cell(0, 1).text = "Operated Kubernetes workloads."
    doc.add_paragraph("Education")
    doc.save(path)

    result = extract_document(str(path), ".docx")

    assert result["text"].index("Candidate resume") < result["text"].index("Experience")
    assert result["text"].index("Experience") < result["text"].index("Platform Engineer")
    assert result["text"].index("Platform Engineer") < result["text"].index("Education")
    assert result["text"].index("Education") < result["text"].index("Contact details")
    assert "Kubernetes" in result["text"]


def test_empty_pdf(tmp_path):
    path = tmp_path / "blank.pdf"
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(path)
    result = extract_document(str(path), ".pdf")
    assert result["text"] == ""


def test_pdf_page_offsets_and_chunks_preserve_citations(tmp_path):
    path = tmp_path / "multi-page.pdf"
    pdf = pymupdf.open()
    first_page = pdf.new_page()
    first_page.insert_text((72, 72), "First page Python experience.")
    second_page = pdf.new_page()
    second_page.insert_text((72, 72), "Second page Kubernetes experience.")
    pdf.save(path)
    pdf.close()

    result = extract_document(str(path), ".pdf")
    first, second = result["metadata"]["pages"]
    assert result["text"][first["start"]:first["end"]] == "First page Python experience."
    assert result["text"][second["start"]:second["end"]] == "Second page Kubernetes experience."
    assert result["text"][first["end"]:second["start"]] == "\n\n"

    chunks = chunk_document(
        result["text"],
        "resume",
        "multi-page.pdf",
        chunk_size=200,
        metadata=result["metadata"],
    )
    assert [(item["page"], item["section"]) for item in chunks] == [
        (1, "Page 1"),
        (2, "Page 2"),
    ]


def test_chunking_overlap_and_stable_ids():
    chunks = chunk_document("A" * 900, "resume", "resume.pdf")
    assert len(chunks) >= 2
    assert len({chunk["id"] for chunk in chunks}) == len(chunks)
    assert chunks[0]["document_type"] == "resume"


@pytest.mark.parametrize(("chunk_size", "overlap"), [(0, 0), (10, 10), (10, -1)])
def test_chunking_rejects_settings_that_cannot_make_progress(chunk_size, overlap):
    with pytest.raises(ValueError):
        chunk_document("some resume text", "resume", "resume.txt", chunk_size, overlap)


def test_scoring():
    requirements = [
        {"status": "supported"},
        {"status": "partial"},
        {"status": "not_found"},
        {"status": "uncertain"},
    ]
    result = evidence_coverage(requirements)
    assert result["evidence_coverage"] == 37.5
    assert result["evaluated_requirements"] == 3
    assert result["uncertain_requirements"] == 1


def test_scoring_reports_required_and_preferred_coverage_separately():
    result = evidence_coverage([
        {"status": "supported", "category": "required"},
        {"status": "not_found", "category": "required"},
        {"status": "partial", "category": "preferred"},
        {"status": "uncertain", "category": "preferred"},
    ])
    assert result["evidence_coverage"] == 37.5
    assert result["mandatory_coverage"] == 50.0
    assert result["mandatory_evaluated_requirements"] == 2
    assert result["preferred_coverage"] == 25.0
    assert result["preferred_evaluated_requirements"] == 1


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


def test_job_parser_separates_company_benefits_and_general_copy():
    parsed = parse_job_description("""
    [Business Overview]
    We provide retail solutions and have a leading global market share.
    [Job Description]
    [Requirements]
    - 3+ years of Java experience.
    - Bachelor's degree in Computer Science.
    - Kubernetes certification is preferred.
    [Responsibilities]
    - Design and operate cloud microservices using Java.
    [Benefits]
    - Health insurance and flexible working.
    [Your Future Profile]
    You can experience international career growth.
    """)

    requirements = parsed["requirements"]
    assert len(requirements) == 4
    assert {item["kind"] for item in requirements} == {"experience", "education", "certification", "responsibility"}
    assert sum(item["category"] == "required" for item in requirements) == 2
    assert sum(item["category"] == "preferred" for item in requirements) == 1
    assert sum(item["category"] == "unknown" for item in requirements) == 1
    assert parsed["context_sections"]["company_information"] == [
        "We provide retail solutions and have a leading global market share."
    ]
    assert parsed["context_sections"]["benefits"] == ["Health insurance and flexible working."]
    assert any("career growth" in text.lower() for text in parsed["context_sections"]["general_descriptions"])
    assert all(len(item["requirement"]) <= 72 for item in requirements)
    evaluated = match_requirements(requirements, [])
    assert evidence_coverage(evaluated)["evaluated_requirements"] == 4


def test_parser_deduplicates_repeated_requirements_and_decodes_entities():
    parsed = parse_job_description(
        "Required skills: Java &amp; cloud experience.\n"
        "Required skills: Java & cloud experience."
    )
    requirements = parsed["requirements"]
    assert len(requirements) == 1
    assert "Java & cloud" in requirements[0]["detail"]


def test_parser_recognizes_symbolic_languages_and_inline_section_labels():
    requirements = extract_requirements(
        "Required skills: C++ and C# experience. Preferred skills: Go and Kubernetes."
    )
    assert len(requirements) == 3
    required = next(item for item in requirements if item["category"] == "required")
    preferred = [item["requirement"] for item in requirements if item["category"] == "preferred"]
    assert "C++" in required["requirement"]
    assert "C#" in required["requirement"]
    assert preferred == ["Go", "Kubernetes"]


def test_ai_analysis_uses_validated_citations_and_requirement_ids():
    class StubLLM:
        model = "mock-model"

        def generate_analysis(self, requirements, _evidence_by_requirement):
            return AIAnalysisOutput(
                role_title="Backend Engineer",
                executive_summary="Resume evidence supports the listed Python experience.",
                summary_evidence=[
                    AIEvidenceQuote(
                        citation_id="resume-chunk",
                        quote="Built backend services with Python.",
                    )
                ],
                requirements=[
                    AIRequirementDecision(
                        requirement_id=requirements[0]["requirement_id"],
                        status="supported",
                        explanation="The resume directly documents Python backend work.",
                        evidence=[
                            AIEvidenceQuote(
                                citation_id="resume-chunk",
                                quote="Built backend services with Python.",
                            )
                        ],
                    )
                ],
                strengths=[],
                transferable_skills=[],
                recommendations=[],
            )

    jd_text = "Required skills: Python experience."
    resume_text = "Built backend services with Python."
    retrieved = [{
        "id": "resume-chunk",
        "text": resume_text,
        "filename": "resume.txt",
        "section": "Resume section 1",
        "document_type": "resume",
    }]
    parsed = extract_requirements(jd_text)
    result = analyze_documents(
        resume_text,
        jd_text,
        [],
        [],
        retrieved,
        StubLLM(),
        "analysis-id",
        {parsed[0]["requirement_id"]: retrieved},
    )
    assert len(result["requirements"]) == 1
    assert result["requirements"][0]["category"] == "required"
    assert "company" not in result["requirements"][0]["requirement"].lower()
    assert result["evaluated_requirements"] == 1
    assert result["analysis_mode"] == "gemini"
    assert result["model"] == "mock-model"
    assert result["requirements"][0]["citation_ids"] == ["resume-chunk"]
    assert result["requirements"][0]["evidence_sources"][0]["quote"] == "Built backend services with Python."


def test_ai_analysis_rejects_unexpected_requirement_and_fabricated_quote():
    class StubLLM:
        model = "mock-model"

        def __init__(self, requirement_id, quote):
            self.requirement_id = requirement_id
            self.quote = quote

        def generate_analysis(self, _requirements, _evidence_by_requirement):
            return AIAnalysisOutput(
                role_title="Backend Engineer",
                executive_summary="Summary.",
                summary_evidence=[AIEvidenceQuote(citation_id="resume-chunk", quote="Built backend services with Python.")],
                requirements=[
                    AIRequirementDecision(
                        requirement_id=self.requirement_id,
                        status="supported",
                        explanation="Evidence is present.",
                        evidence=[AIEvidenceQuote(citation_id="resume-chunk", quote=self.quote)],
                    )
                ],
                strengths=[],
                transferable_skills=[],
                recommendations=[],
            )

    jd_text = "Required skills: Python experience."
    parsed = extract_requirements(jd_text)
    retrieved = [{"id": "resume-chunk", "text": "Built backend services with Python."}]

    with pytest.raises(AIOutputError):
        analyze_documents(
            retrieved[0]["text"], jd_text, [], [], retrieved,
            StubLLM("unrecognized-requirement", "Built backend services with Python."),
            "analysis-id", {parsed[0]["requirement_id"]: retrieved},
        )
    with pytest.raises(AIOutputError):
        analyze_documents(
            retrieved[0]["text"], jd_text, [], [], retrieved,
            StubLLM(parsed[0]["requirement_id"], "Led a team of 12 engineers."),
            "analysis-id", {parsed[0]["requirement_id"]: retrieved},
        )
    with pytest.raises(AIOutputError):
        analyze_documents(
            retrieved[0]["text"], jd_text, [], [], retrieved,
            StubLLM(parsed[0]["requirement_id"], "Built backend services"),
            "analysis-id", {parsed[0]["requirement_id"]: retrieved},
        )


def test_ai_analysis_requires_neutral_summary_when_retrieval_has_no_evidence():
    class StubLLM:
        model = "mock-model"

        def generate_analysis(self, _requirements, _evidence_by_requirement):
            return AIAnalysisOutput(
                role_title="Target role",
                executive_summary="The candidate has strong cloud architecture experience.",
                summary_evidence=[],
                requirements=[],
                strengths=[],
                transferable_skills=[],
                recommendations=[],
            )

    with pytest.raises(AIOutputError):
        analyze_documents(
            "", "A general company overview.", [], [], [], StubLLM(), "analysis-id", {}
        )

    class NeutralStubLLM(StubLLM):
        def generate_analysis(self, _requirements, _evidence_by_requirement):
            result = super().generate_analysis(_requirements, _evidence_by_requirement)
            result.executive_summary = NO_EVIDENCE_SUMMARY
            return result

    result = analyze_documents(
        "", "A general company overview.", [], [], [], NeutralStubLLM(), "analysis-id", {}
    )
    assert result["executive_summary"] == NO_EVIDENCE_SUMMARY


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
