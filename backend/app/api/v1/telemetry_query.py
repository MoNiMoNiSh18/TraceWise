
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.resources import APIKey
from app.schemas.telemetry_query import (
    LogQueryResponse,
    MetricQueryResponse,
    TraceQueryResponse,
)
from app.services.telemetry_query import (
    query_logs,
    query_metrics,
    query_traces,
)


router = APIRouter(
    prefix="/telemetry",
    tags=["Telemetry Query"],
)


def validate_time_range(
    start_time: datetime | None,
    end_time: datetime | None,
):
    for value in (start_time, end_time):
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise HTTPException(
                status_code=422,
                detail="Time filters must include a timezone",
            )

    if (
        start_time is not None
        and end_time is not None
        and start_time >= end_time
    ):
        raise HTTPException(
            status_code=422,
            detail="start_time must be earlier than end_time",
        )


@router.get("/logs", response_model=LogQueryResponse)
def get_logs(
    service_id: UUID,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    level: Literal[
        "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
    ] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("logs:read")),
):
    validate_time_range(start_time, end_time)

    return query_logs(
        db, api_key, service_id,
        start_time, end_time, level, limit, offset,
    )


@router.get("/metrics", response_model=MetricQueryResponse)
def get_metrics(
    service_id: UUID,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    metric_name: str | None = Query(
        default=None, min_length=1, max_length=150
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("metrics:read")),
):
    validate_time_range(start_time, end_time)

    return query_metrics(
        db, api_key, service_id,
        start_time, end_time, metric_name, limit, offset,
    )


@router.get("/traces", response_model=TraceQueryResponse)
def get_traces(
    service_id: UUID,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    trace_id: str | None = Query(
        default=None, pattern=r"^[0-9a-fA-F]{32}$"
    ),
    status: Literal["UNSET", "OK", "ERROR"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("traces:read")),
):
    validate_time_range(start_time, end_time)

    return query_traces(
        db, api_key, service_id,
        start_time, end_time, trace_id, status, limit, offset,
    )
