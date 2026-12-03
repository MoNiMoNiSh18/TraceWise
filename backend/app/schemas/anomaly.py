
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AnomalyDetectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: UUID
    window_minutes: int = Field(default=5, ge=1, le=60)
    baseline_minutes: int = Field(default=60, ge=10, le=1440)
    min_samples: int = Field(default=5, ge=3, le=1000)

    @model_validator(mode="after")
    def validate_windows(self):
        if self.baseline_minutes <= self.window_minutes:
            raise ValueError(
                "baseline_minutes must be greater than window_minutes"
            )
        return self


class AnomalyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    environment_id: UUID
    service_id: UUID
    anomaly_type: str
    severity: str
    status: str
    score: float
    summary: str
    detected_at: datetime
    resolved_at: datetime | None
    details: dict


class AnomalyDetectionResponse(BaseModel):
    created: int
    skipped_insufficient_data: int
    anomalies: list[AnomalyResponse]


class AnomalyListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AnomalyResponse]
