
from datetime import datetime
from uuid import UUID
from typing import Any

from pydantic import BaseModel, ConfigDict


class TimelineEventResponse(BaseModel):
    id: UUID
    event_type: str
    timestamp: datetime
    service_id: UUID | None = None
    service_name: str | None = None
    severity: str | None = None
    source_type: str | None = None
    source_id: UUID | None = None
    summary: str
    details: dict[str, Any] = {}


class TimelineCandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID | None
    title: str
    explanation: str
    confidence_score: float
    rank: int
    created_at: datetime


class InvestigationTimelineResponse(BaseModel):
    incident_id: UUID
    incident_title: str
    incident_status: str
    incident_severity: str
    started_at: datetime
    event_count: int
    events: list[TimelineEventResponse]
    candidates: list[TimelineCandidateResponse]
