from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl


class RequirementStatus(str, Enum):
    PASS = "PASS"
    PARTIAL = "PARTIAL"
    FAIL = "FAIL"


class JiraTicket(BaseModel):
    ticket_id: str | None = None
    summary: str
    description: str = ""
    acceptance_criteria: str = ""


class Requirement(BaseModel):
    id: int
    text: str


class PRFileChange(BaseModel):
    filename: str
    patch: str = ""
    additions: int = 0
    deletions: int = 0


class PRData(BaseModel):
    pr_url: HttpUrl
    title: str = ""
    body: str = ""
    commit_messages: list[str] = Field(default_factory=list)
    files: list[PRFileChange] = Field(default_factory=list)


class RequirementEvaluation(BaseModel):
    requirement_id: int
    requirement_text: str
    status: RequirementStatus
    reasoning: str
    evidence_file: str | None = None
    evidence_line: int | None = None
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class EvaluationResult(BaseModel):
    verdict: RequirementStatus
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    requirements: list[RequirementEvaluation] = Field(default_factory=list)
    notes: str = ""


class EvaluationRequest(BaseModel):
    jira_ticket_id: str | None = None
    jira_ticket: JiraTicket | None = None
    pr_url: HttpUrl


class EvaluationResponse(BaseModel):
    verdict: RequirementStatus
    confidence: float
    requirements: list[RequirementEvaluation]
    notes: str


class AgentState(BaseModel):
    jira_ticket_id: str | None = None
    jira_ticket: JiraTicket | None = None
    requirements: list[Requirement] = Field(default_factory=list)
    pr_url: HttpUrl | None = None
    pr_data: PRData | None = None
    code_summary: str = ""
    evaluations: list[RequirementEvaluation] = Field(default_factory=list)
    result: EvaluationResult | None = None
    error: str | None = None


class OpenAIJSONResult(BaseModel):
    """Generic envelope to parse JSON from model responses."""

    data: dict[str, Any] = Field(default_factory=dict)
    source: Literal["llm", "fallback"] = "fallback"
