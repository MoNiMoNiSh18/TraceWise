from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TelemetryBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: UUID


class LogRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    message: str = Field(min_length=1, max_length=10000)
    timestamp: datetime
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value


class MetricRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric_name: str = Field(min_length=1, max_length=150)
    value: float = Field(allow_inf_nan=False)
    unit: str | None = Field(default=None, max_length=30)
    timestamp: datetime
    labels: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value


class TraceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(pattern=r"^[0-9a-fA-F]{32}$")
    span_id: str = Field(pattern=r"^[0-9a-fA-F]{16}$")
    parent_span_id: str | None = Field(
        default=None, pattern=r"^[0-9a-fA-F]{16}$"
    )
    operation_name: str = Field(min_length=1, max_length=200)
    started_at: datetime
    ended_at: datetime | None = None
    status: Literal["UNSET", "OK", "ERROR"] = "UNSET"
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("started_at", "ended_at")
    @classmethod
    def require_timezone(cls, value):
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError("timestamps must include a timezone")
        return value

    @model_validator(mode="after")
    def validate_time_order(self):
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError("ended_at cannot precede started_at")
        return self


class LogBatch(TelemetryBatch):
    records: list[LogRecord] = Field(min_length=1, max_length=500)


class MetricBatch(TelemetryBatch):
    records: list[MetricRecord] = Field(min_length=1, max_length=500)


class TraceBatch(TelemetryBatch):
    records: list[TraceRecord] = Field(min_length=1, max_length=500)


class IngestionResponse(BaseModel):
    accepted: int
    message: str = "Telemetry successfully ingested"
