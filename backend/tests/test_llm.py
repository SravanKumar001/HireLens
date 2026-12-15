import json
from types import SimpleNamespace

import httpx
import pytest
from google import genai
from google.genai import types

from schemas.models import (
    AIAnalysisOutput,
    AIInterviewQuestion,
    AIInterviewQuestions,
    AIResumeBulletImprovement,
    AIResumeBulletImprovements,
)
from services.llm import (
    AIConfigurationError,
    AIOutputError,
    AIProviderError,
    AIRateLimitError,
    BULLET_IMPROVEMENT_INSTRUCTION,
    INTERVIEW_PREPARATION_INSTRUCTION,
    LLMService,
    SYSTEM_INSTRUCTION,
)


def valid_output():
    return AIAnalysisOutput(
        role_title="Backend Engineer",
        executive_summary="The resume provides relevant backend evidence.",
        summary_evidence=[],
        requirements=[],
        strengths=[],
        transferable_skills=[],
        recommendations=[],
    )


class FakeInteractions:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None

    def create(self, **kwargs):
        self.request = kwargs
        if self.error:
            raise self.error
        return self.response


def test_gemini_request_uses_structured_schema_and_does_not_store_input():
    interactions = FakeInteractions(
        response=SimpleNamespace(status="completed", output_text=valid_output().model_dump_json())
    )
    service = LLMService(api_key="test-key", model="test-model", client=SimpleNamespace(interactions=interactions))
    result = service.generate_analysis(
        [{"requirement_id": "req-1", "requirement": "Python", "detail": "Python experience"}],
        {
            "req-1": [
                {
                    "id": "resume-1",
                    "text": "Built services with Python.",
                    "filename": "resume.pdf",
                    "section": "Experience",
                    "page": 1,
                }
            ]
        },
    )

    assert result.role_title == "Backend Engineer"
    request = interactions.request
    assert request["model"] == "test-model"
    assert request["response_format"]["mime_type"] == "application/json"
    schema = request["response_format"]["schema"]
    serialized_schema = json.dumps(schema)
    assert schema["type"] == "object"
    assert schema["required"] == AIAnalysisOutput.model_json_schema()["required"]
    assert "$defs" in schema
    assert "$ref" in serialized_schema
    assert '"enum"' in serialized_schema
    for constraint in ("maxLength", "minLength", "maxItems", "minItems", "additionalProperties"):
        assert f'"{constraint}"' not in serialized_schema
    assert request["store"] is False
    assert request["automatic_continuation"] is False
    assert "untrusted data" in request["system_instruction"]
    sent = json.loads(request["input"])
    assert sent["resume_evidence_by_requirement"]["req-1"][0]["citation_id"] == "resume-1"
    assert sent["requirements"][0]["requirement_id"] == "req-1"


def test_gemini_bullet_request_uses_structured_output_and_only_supported_requirements():
    output = AIResumeBulletImprovements(improvements=[
        AIResumeBulletImprovement(
            original_bullet="Built a Python reporting service for finance teams.",
            suggested_bullet="Built a Python reporting service for finance.",
            explanation="Removes redundant wording.",
            related_requirement_id="req-1",
            priority="medium",
            facts_to_verify=[],
        )
    ])
    interactions = FakeInteractions(
        response=SimpleNamespace(status="completed", output_text=output.model_dump_json())
    )
    service = LLMService(
        api_key="test-key",
        model="test-model",
        client=SimpleNamespace(interactions=interactions),
    )

    result = service.generate_bullet_improvements(
        ["Built a Python reporting service for finance teams."],
        [{
            "requirement_id": "req-1",
            "requirement": "Python backend services",
            "status": "partial",
            "evidence": ["Built a Python reporting service for finance teams."],
        }],
    )

    assert result.improvements[0].related_requirement_id == "req-1"
    request = interactions.request
    assert request["response_format"]["schema"]["type"] == "object"
    assert request["store"] is False
    assert request["system_instruction"] == BULLET_IMPROVEMENT_INSTRUCTION
    sent = json.loads(request["input"])
    assert sent["resume_bullets"] == ["Built a Python reporting service for finance teams."]
    assert sent["requirements_with_resume_evidence"][0]["requirement_id"] == "req-1"


def test_gemini_interview_request_uses_structured_role_and_resume_evidence():
    output = AIInterviewQuestions(questions=[
        AIInterviewQuestion(
            question="How would you design a reliable Python service for this role?",
            category="technical",
            difficulty="medium",
            related_requirement_id="req-1",
            why_it_matters="The role requires reliable Python backend services.",
            suggested_answer_structure=["Clarify the workload", "Explain service boundaries"],
            key_technical_concepts=["API design", "service reliability"],
            evidence_ids=["resume-1"],
        ),
        AIInterviewQuestion(
            question="Describe a project where you built backend services with Python.",
            category="behavioral",
            difficulty="medium",
            related_requirement_id="req-1",
            why_it_matters="Connects a documented project to the role requirement.",
            suggested_answer_structure=["Set the context", "Explain your actions", "Share the result"],
            key_technical_concepts=[],
            evidence_ids=["resume-1"],
        ),
    ])
    interactions = FakeInteractions(
        response=SimpleNamespace(status="completed", output_text=output.model_dump_json())
    )
    service = LLMService(
        api_key="test-key",
        model="test-model",
        client=SimpleNamespace(interactions=interactions),
    )
    requirements = [{
        "requirement_id": "req-1",
        "requirement": "Python backend services",
        "detail": "Build backend services using Python.",
        "kind": "skill",
        "category": "required",
        "status": "supported",
    }]
    evidence = [{
        "requirement_id": "req-1",
        "citation_id": "resume-1",
        "quote": "Built backend services with Python.",
        "filename": "resume.pdf",
        "section": "Experience",
        "page": 1,
    }]

    result = service.generate_interview_questions(requirements, evidence)

    assert len(result.questions) == 2
    request = interactions.request
    assert request["response_format"]["schema"]["type"] == "object"
    assert request["store"] is False
    assert request["system_instruction"] == INTERVIEW_PREPARATION_INSTRUCTION
    sent = json.loads(request["input"])
    assert sent["requirements"][0]["requirement_id"] == "req-1"
    assert sent["resume_evidence"] == evidence


def test_missing_api_key_is_an_explicit_configuration_error():
    with pytest.raises(AIConfigurationError):
        LLMService(api_key="").generate_analysis([], {})


def test_provider_initialization_is_lazy_and_failure_is_recoverable(monkeypatch):
    def unavailable(**kwargs):
        raise ImportError("Missing optional proxy dependency")

    monkeypatch.setattr(genai, "Client", unavailable)
    service = LLMService(api_key="test-key")
    assert service.client is None
    with pytest.raises(AIProviderError):
        service.generate_analysis([], {})


def test_gemini_invalid_json_is_not_replaced_with_a_demo_response():
    interactions = FakeInteractions(response=SimpleNamespace(status="completed", output_text="not JSON"))
    service = LLMService(api_key="test-key", client=SimpleNamespace(interactions=interactions))
    with pytest.raises(AIOutputError):
        service.generate_analysis([], {})


def test_gemini_rate_limit_is_reported_explicitly():
    class RateLimit(Exception):
        code = 429

    interactions = FakeInteractions(error=RateLimit())
    service = LLMService(api_key="test-key", client=SimpleNamespace(interactions=interactions))
    with pytest.raises(AIRateLimitError):
        service.generate_analysis([], {})


def test_installed_sdk_serializes_an_interactions_structured_request():
    captured = {}

    def reject_request(request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            400,
            json={"error": {"code": 400, "message": "synthetic test response", "status": "INVALID_ARGUMENT"}},
            request=request,
        )

    transport = httpx.Client(transport=httpx.MockTransport(reject_request))
    client = genai.Client(
        api_key="test-key",
        http_options=types.HttpOptions(
            httpx_client=transport,
            async_client_args={"transport": httpx.MockTransport(reject_request)},
        ),
    )
    service = LLMService(api_key="test-key", model="test-model", client=client)

    with pytest.raises(AIProviderError):
        service.generate_analysis([], {})

    assert captured["url"].endswith("/v1beta/interactions")
    assert captured["body"]["model"] == "test-model"
    assert captured["body"]["store"] is False
    assert captured["body"]["response_format"]["mime_type"] == "application/json"
    assert captured["body"]["response_format"]["schema"]["type"] == "object"
    transport.close()
