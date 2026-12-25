from datetime import datetime
from typing import Any, Literal
from uuid import UUID
import json
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_METADATA_BYTES = 16 * 1024
MAX_METADATA_DEPTH = 8


def validate_metadata(value: dict[str, Any]) -> dict[str, Any]:
    def check_depth(item: Any, depth: int = 1) -> None:
        if depth > MAX_METADATA_DEPTH:
            raise ValueError(
                f"Metadata nesting cannot exceed {MAX_METADATA_DEPTH} levels"
            )

        if isinstance(item, dict):
            for child in item.values():
                check_depth(child, depth + 1)

        elif isinstance(item, list):
            for child in item:
                check_depth(child, depth + 1)

    check_depth(value)

    try:
        serialized = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Metadata must contain valid JSON values") from exc

    if len(serialized) > MAX_METADATA_BYTES:
        raise ValueError(
            f"Metadata cannot exceed {MAX_METADATA_BYTES} bytes"
        )

    return value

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

    @field_validator("message")
    @classmethod
    def validate_message(cls, value):
        if not value.strip():
            raise ValueError("message cannot be blank")

        return value


    @field_validator("attributes")
    @classmethod
    def validate_attributes(cls, value):
        return validate_metadata(value)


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

    @field_validator("metric_name")
    @classmethod
    def validate_metric_name(cls, value):
        if not value.strip():
            raise ValueError("metric_name cannot be blank")

        return value


    @field_validator("labels")
    @classmethod
    def validate_labels(cls, value):
        return validate_metadata(value)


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

    @field_validator("operation_name")
    @classmethod
    def validate_operation_name(cls, value):
        if not value.strip():
            raise ValueError("operation_name cannot be blank")

        return value


    @field_validator("attributes")
    @classmethod
    def validate_attributes(cls, value):
        return validate_metadata(value)


class LogBatch(TelemetryBatch):
    records: list[LogRecord] = Field(min_length=1, max_length=500)


class MetricBatch(TelemetryBatch):
    records: list[MetricRecord] = Field(min_length=1, max_length=500)


class TraceBatch(TelemetryBatch):
    records: list[TraceRecord] = Field(min_length=1, max_length=500)


class IngestionResponse(BaseModel):
    accepted: int
    message: str = "Telemetry successfully ingested"
