from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class LogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    level: str
    message: str
    recorded_at: datetime
    attributes: dict[str, Any]


class MetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    metric_name: str
    value: float
    unit: str | None
    recorded_at: datetime
    labels: dict[str, Any]


class TraceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    trace_id: str
    span_id: str
    parent_span_id: str | None
    operation_name: str
    started_at: datetime
    ended_at: datetime | None
    status: str
    attributes: dict[str, Any]


class LogQueryResponse(BaseModel):
    items: list[LogResponse]
    total: int
    limit: int
    offset: int


class MetricQueryResponse(BaseModel):
    items: list[MetricResponse]
    total: int
    limit: int
    offset: int


class TraceQueryResponse(BaseModel):
    items: list[TraceResponse]
    total: int
    limit: int
    offset: int
