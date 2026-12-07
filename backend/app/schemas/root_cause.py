
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RootCauseInvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pre_window_minutes: int = Field(
        default=10,
        ge=0,
        le=120,
    )

    post_window_minutes: int = Field(
        default=30,
        ge=0,
        le=240,
    )


class RootCauseCandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID | None
    title: str
    explanation: str
    confidence_score: float = Field(ge=0, le=1)
    rank: int = Field(ge=1)
    evidence_ids: list[str]


class RootCauseInvestigationResponse(BaseModel):
    incident_id: UUID
    candidate_count: int
    ranking_method: str
    candidates: list[RootCauseCandidateResponse]
