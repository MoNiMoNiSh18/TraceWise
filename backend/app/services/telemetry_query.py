
from uuid import UUID
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.resources import APIKey
from app.models.telemetry import LogEvent, MetricPoint, TraceSpan
from app.services.ingestion import resolve_authorized_service


def query_logs(
    db: Session,
    api_key: APIKey,
    service_id: UUID,
    start_time: datetime | None,
    end_time: datetime | None,
    level: str | None,
    limit: int,
    offset: int,
):
    service = resolve_authorized_service(
        db, api_key, service_id
    )

    filters = [
        LogEvent.organization_id == api_key.organization_id,
        LogEvent.service_id == service.id,
    ]

    if start_time is not None:
        filters.append(LogEvent.recorded_at >= start_time)

    if end_time is not None:
        filters.append(LogEvent.recorded_at < end_time)

    if level is not None:
        filters.append(LogEvent.level == level)

    total = db.scalar(
        select(func.count())
        .select_from(LogEvent)
        .where(*filters)
    ) or 0

    items = db.scalars(
        select(LogEvent)
        .where(*filters)
        .order_by(
            LogEvent.recorded_at.desc(),
            LogEvent.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def query_metrics(
    db: Session,
    api_key: APIKey,
    service_id: UUID,
    start_time: datetime | None,
    end_time: datetime | None,
    metric_name: str | None,
    limit: int,
    offset: int,
):
    service = resolve_authorized_service(
        db, api_key, service_id
    )

    filters = [
        MetricPoint.organization_id == api_key.organization_id,
        MetricPoint.service_id == service.id,
    ]

    if start_time is not None:
        filters.append(MetricPoint.recorded_at >= start_time)

    if end_time is not None:
        filters.append(MetricPoint.recorded_at < end_time)

    if metric_name is not None:
        filters.append(MetricPoint.metric_name == metric_name)

    total = db.scalar(
        select(func.count())
        .select_from(MetricPoint)
        .where(*filters)
    ) or 0

    items = db.scalars(
        select(MetricPoint)
        .where(*filters)
        .order_by(
            MetricPoint.recorded_at.desc(),
            MetricPoint.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def query_traces(
    db: Session,
    api_key: APIKey,
    service_id: UUID,
    start_time: datetime | None,
    end_time: datetime | None,
    trace_id: str | None,
    status: str | None,
    limit: int,
    offset: int,
):
    service = resolve_authorized_service(
        db, api_key, service_id
    )

    filters = [
        TraceSpan.organization_id == api_key.organization_id,
        TraceSpan.service_id == service.id,
    ]

    if start_time is not None:
        filters.append(TraceSpan.started_at >= start_time)

    if end_time is not None:
        filters.append(TraceSpan.started_at < end_time)

    if trace_id is not None:
        filters.append(TraceSpan.trace_id == trace_id)

    if status is not None:
        filters.append(TraceSpan.status == status)

    total = db.scalar(
        select(func.count())
        .select_from(TraceSpan)
        .where(*filters)
    ) or 0

    items = db.scalars(
        select(TraceSpan)
        .where(*filters)
        .order_by(
            TraceSpan.started_at.desc(),
            TraceSpan.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }
