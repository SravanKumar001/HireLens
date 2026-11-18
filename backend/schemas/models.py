from pydantic import BaseModel, Field
from typing import Literal, Optional, Any


class AnalyzeRequest(BaseModel):
    resume_text: str = Field(min_length=1)
    resume_filename: str = ""
    jd_text: str = Field(min_length=1)
    jd_filename: str = ""
    resume_metadata: dict[str, Any] = Field(default_factory=dict)
    resume_document_id: str = ""
    jd_document_id: str = ""


class Requirement(BaseModel):
    requirement: str
    category: Literal["required", "preferred", "unknown"] = "unknown"
    status: Literal["supported", "partial", "not_found", "uncertain"]
    evidence: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    explanation: str = ""
    suggested_improvement: str = ""
