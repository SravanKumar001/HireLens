from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated, Any, Literal


class PreviewRequest(BaseModel):
    jd_text: str = Field(min_length=1, max_length=40_000)


class AnalyzeRequest(BaseModel):
    mode: Literal["local", "gemini"] = "local"
    role_title: str = Field(default="", max_length=120)
    resume_text: str = Field(min_length=1, max_length=150_000)
    resume_filename: str = ""
    jd_text: str = Field(min_length=1, max_length=40_000)
    jd_filename: str = ""
    resume_metadata: dict[str, Any] = Field(default_factory=dict)
    resume_document_id: str = ""
    jd_document_id: str = ""


class AccountCreateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class ProfileUpdateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)


class PasswordUpdateRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class SavedAnalysisRequest(BaseModel):
    is_saved: bool


class Requirement(BaseModel):
    requirement_id: str = ""
    requirement: str
    detail: str = ""
    kind: Literal["skill", "experience", "responsibility", "education", "certification"] = "skill"
    category: Literal["required", "preferred", "unknown"] = "unknown"
    status: Literal["supported", "partial", "not_found", "uncertain"]
    evidence: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    explanation: str = ""
    suggested_improvement: str = ""


class AIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AIEvidenceQuote(AIModel):
    citation_id: str = Field(min_length=1, max_length=80)
    quote: str = Field(min_length=1, max_length=400)


class AIRequirementDecision(AIModel):
    requirement_id: str = Field(min_length=1, max_length=80)
    status: Literal["supported", "partial", "not_found", "uncertain"]
    explanation: str = Field(min_length=1, max_length=500)
    evidence: list[AIEvidenceQuote] = Field(max_length=3)


class AIEvidenceClaim(AIModel):
    claim: str = Field(min_length=1, max_length=240)
    evidence: list[AIEvidenceQuote] = Field(min_length=1, max_length=3)


class AITransferableSkill(AIModel):
    skill: str = Field(min_length=1, max_length=100)
    related_requirement_id: str = Field(min_length=1, max_length=80)
    rationale: str = Field(min_length=1, max_length=300)
    evidence: list[AIEvidenceQuote] = Field(min_length=1, max_length=3)


class AIRecommendation(AIModel):
    title: str = Field(min_length=1, max_length=100)
    suggestion: str = Field(min_length=1, max_length=400)
    related_requirement_ids: list[str] = Field(min_length=1, max_length=3)
    priority: Literal["high", "medium", "low"]
    facts_to_verify: list[str] = Field(max_length=4)


class AIResumeBulletImprovement(AIModel):
    original_bullet: str = Field(min_length=1, max_length=600)
    suggested_bullet: str = Field(min_length=1, max_length=600)
    explanation: str = Field(min_length=1, max_length=300)
    related_requirement_id: str = Field(min_length=1, max_length=80)
    priority: Literal["high", "medium", "low"]
    facts_to_verify: list[str] = Field(max_length=4)


class AIResumeBulletImprovements(AIModel):
    improvements: list[AIResumeBulletImprovement] = Field(max_length=12)


InterviewPoint = Annotated[str, Field(min_length=1, max_length=120)]


class AIInterviewQuestion(AIModel):
    question: str = Field(min_length=12, max_length=300)
    category: Literal["technical", "behavioral"]
    difficulty: Literal["easy", "medium", "hard"]
    related_requirement_id: str = Field(min_length=1, max_length=80)
    why_it_matters: str = Field(min_length=1, max_length=250)
    suggested_answer_structure: list[InterviewPoint] = Field(min_length=2, max_length=5)
    key_technical_concepts: list[InterviewPoint] = Field(max_length=8)
    evidence_ids: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(max_length=3)


class AIInterviewQuestions(AIModel):
    questions: list[AIInterviewQuestion] = Field(min_length=2, max_length=12)


class AIAnalysisOutput(AIModel):
    role_title: str = Field(min_length=1, max_length=120)
    executive_summary: str = Field(min_length=1, max_length=600)
    summary_evidence: list[AIEvidenceQuote] = Field(max_length=3)
    requirements: list[AIRequirementDecision] = Field(max_length=30)
    strengths: list[AIEvidenceClaim] = Field(max_length=5)
    transferable_skills: list[AITransferableSkill] = Field(max_length=5)
    recommendations: list[AIRecommendation] = Field(max_length=8)
