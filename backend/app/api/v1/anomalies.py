from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.intelligence import Anomaly
from app.models.resources import APIKey
from app.schemas.anomaly import (
    AnomalyDetectionRequest,
    AnomalyDetectionResponse,
    AnomalyListResponse,
)
from app.services.anomaly_detection import analyze_metrics
from app.services.ingestion import resolve_authorized_service


router = APIRouter(prefix="/anomalies", tags=["Anomalies"])


@router.post(
    "/detect",
    response_model=AnomalyDetectionResponse,
)
def detect_anomalies(
    payload: AnomalyDetectionRequest,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("anomalies:write")),
):
    try:
        return analyze_metrics(
            db=db,
            api_key=api_key,
            service_id=payload.service_id,
            window_minutes=payload.window_minutes,
            baseline_minutes=payload.baseline_minutes,
            min_samples=payload.min_samples,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get(
    "",
    response_model=AnomalyListResponse,
)
def list_anomalies(
    service_id: UUID,
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("anomalies:read")),
):
    if severity is not None and severity not in {
        "LOW", "MEDIUM", "HIGH", "CRITICAL"
    }:
        raise HTTPException(status_code=422, detail="Invalid severity")

    if status is not None and status not in {
        "OPEN", "ACKNOWLEDGED", "RESOLVED"
    }:
        raise HTTPException(status_code=422, detail="Invalid status")

    # This also enforces environment restrictions for scoped API keys.
    service = resolve_authorized_service(db, api_key, service_id)

    filters = [
        Anomaly.organization_id == api_key.organization_id,
        Anomaly.environment_id == service.environment_id,
        Anomaly.service_id == service.id,
    ]

    if severity:
        filters.append(Anomaly.severity == severity)

    if status:
        filters.append(Anomaly.status == status)

    total = db.scalar(
        select(func.count())
        .select_from(Anomaly)
        .where(*filters)
    )

    items = db.scalars(
        select(Anomaly)
        .where(*filters)
        .order_by(Anomaly.detected_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "total": total or 0,
        "limit": limit,
        "offset": offset,
        "items": items,
    }
