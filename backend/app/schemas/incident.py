from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class IncidentCorrelationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: UUID

    lookback_minutes: int = Field(
        default=60,
        ge=1,
        le=1440,
    )

    correlation_window_minutes: int = Field(
        default=10,
        ge=1,
        le=120,
    )

    min_anomalies: int = Field(
        default=2,
        ge=2,
        le=20,
    )

    @model_validator(mode="after")
    def validate_windows(self):
        if self.lookback_minutes < self.correlation_window_minutes:
            raise ValueError(
                "lookback_minutes must be greater than or equal "
                "to correlation_window_minutes"
            )

        return self


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    environment_id: UUID
    title: str
    description: str | None
    severity: str
    status: str
    started_at: datetime
    resolved_at: datetime | None
    evidence_count: int = Field(ge=0)
    acknowledged_at: datetime | None = None


class IncidentCorrelationResponse(BaseModel):
    created: int
    skipped_insufficient_anomalies: int
    skipped_already_correlated: int
    incidents: list[IncidentResponse]


class IncidentListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[IncidentResponse]


class IncidentLifecycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(
        default=None,
        max_length=1000,
    )


class IncidentEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    event_type: str
    previous_status: str | None
    new_status: str | None
    description: str | None
    actor_api_key_id: UUID | None
    created_at: datetime


class IncidentHistoryResponse(BaseModel):
    incident_id: UUID
    events: list[IncidentEventResponse]


class IncidentCorrelationResponse(BaseModel):
    created: int
    attached: int = 0
    skipped_insufficient_anomalies: int
    skipped_already_correlated: int
    incidents: list[IncidentResponse]
