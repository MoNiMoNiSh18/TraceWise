
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InvestigationFactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fact_type: str
    description: str
    timestamp: datetime | None = None
    service_id: UUID | None = None
    service_name: str | None = None
    severity: str | None = None
    evidence_ids: list[UUID] = Field(default_factory=list)


class SupportingEvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evidence_id: UUID
    classification: Literal["DIRECT", "CONTEXTUAL", "OTHER"]
    source_type: str
    summary: str
    observed_at: datetime
    service_id: UUID | None = None
    service_name: str | None = None
    severity: str | None = None


class InvestigationHypothesisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    candidate_id: UUID
    rank: int
    service_id: UUID | None = None
    service_name: str | None = None
    title: str
    explanation: str
    heuristic_score: float = Field(ge=0, le=1)
    evidence_count: int = Field(ge=0)
    direct_evidence_count: int = Field(ge=0)
    contextual_evidence_count: int = Field(ge=0)
    dependency_relationship: str
    supporting_evidence: list[SupportingEvidenceResponse]


class InvestigationGapResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    severity: Literal["LOW", "MEDIUM", "HIGH"]
    description: str


class RecommendedCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    priority: Literal["LOW", "MEDIUM", "HIGH"]
    title: str
    reason: str
    suggested_action: str
    related_service_id: UUID | None = None


class InvestigationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: UUID
    incident_title: str
    incident_status: str
    incident_severity: str
    started_at: datetime
    investigation_status: Literal["INVESTIGATED"]
    ranking_method: str
    observed_facts: list[InvestigationFactResponse]
    ranked_hypotheses: list[InvestigationHypothesisResponse]
    inconclusive_signals: list[str]
    missing_evidence: list[InvestigationGapResponse]
    recommended_checks: list[RecommendedCheckResponse]
