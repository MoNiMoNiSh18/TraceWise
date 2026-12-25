from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.resources import APIKey, Service
from app.models.telemetry import LogEvent, MetricPoint, TraceSpan
from app.schemas.telemetry import LogBatch, MetricBatch, TraceBatch


def resolve_authorized_service(
    db: Session,
    api_key: APIKey,
    service_id,
) -> Service:
    statement = select(Service).where(
        Service.id == service_id,
        Service.organization_id == api_key.organization_id,
    )

    # Environment-scoped keys cannot access services in other environments.
    if api_key.environment_id is not None:
        statement = statement.where(
            Service.environment_id == api_key.environment_id
        )

    service = db.scalar(statement)

    if service is None:
        raise HTTPException(
            status_code=404,
            detail="Service not found in the API key's permitted scope",
        )

    return service


def store_logs(
    db: Session,
    api_key: APIKey,
    batch: LogBatch,
) -> int:
    service = resolve_authorized_service(db, api_key, batch.service_id)

    records = [
        LogEvent(
            organization_id=api_key.organization_id,
            environment_id=service.environment_id,
            service_id=service.id,
            level=record.level,
            message=record.message,
            recorded_at=record.timestamp,
            attributes=record.attributes,
        )
        for record in batch.records
    ]

    try:
        db.add_all(records)
        db.commit()

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Telemetry ingestion failed. No records were stored.",
        ) from exc

    return len(records)


def store_metrics(
    db: Session,
    api_key: APIKey,
    batch: MetricBatch,
) -> int:
    service = resolve_authorized_service(db, api_key, batch.service_id)

    records = [
        MetricPoint(
            organization_id=api_key.organization_id,
            environment_id=service.environment_id,
            service_id=service.id,
            metric_name=record.metric_name,
            value=record.value,
            unit=record.unit,
            recorded_at=record.timestamp,
            labels=record.labels,
        )
        for record in batch.records
    ]

    try:
        db.add_all(records)
        db.commit()
    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Telemetry ingestion failed. No records were stored.",
        ) from exc

    return len(records)


def store_traces(
    db: Session,
    api_key: APIKey,
    batch: TraceBatch,
) -> int:
    service = resolve_authorized_service(
        db,
        api_key,
        batch.service_id,
    )

    records = [
        TraceSpan(
            organization_id=api_key.organization_id,
            environment_id=service.environment_id,
            service_id=service.id,
            trace_id=record.trace_id,
            span_id=record.span_id,
            parent_span_id=record.parent_span_id,
            operation_name=record.operation_name,
            started_at=record.started_at,
            ended_at=record.ended_at,
            status=record.status,
            attributes=record.attributes,
        )
        for record in batch.records
    ]

    try:
        db.add_all(records)
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        sqlstate = (
            getattr(exc.orig, "sqlstate", None)
            or getattr(exc.orig, "pgcode", None)
        )

        if sqlstate == "23505":
            raise HTTPException(
                status_code=409,
                detail="One or more trace spans already exist for this service",
            ) from exc

        raise HTTPException(
            status_code=500,
            detail="Telemetry ingestion failed. No records were stored.",
        ) from exc

    except Exception:
        db.rollback()
        raise

    return len(records)