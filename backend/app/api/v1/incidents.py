from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.intelligence import Evidence, Incident
from app.models.resources import APIKey
from app.schemas.incident import (
    IncidentCorrelationRequest,
    IncidentCorrelationResponse,
    IncidentListResponse,
)
from app.services.incident_correlation import (
    IncidentCorrelationConflict,
    correlate_anomalies,
)

from app.schemas.incident import (
    IncidentLifecycleRequest,
    IncidentEventResponse,
    IncidentHistoryResponse,
)

from app.services.incident_lifecycle import (
    IncidentLifecycleConflict,
    transition_incident,
    get_incident_history,
)

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def perform_lifecycle_action(
    incident_id: UUID,
    action: str,
    payload: IncidentLifecycleRequest,
    api_key: APIKey,
    db: Session,
):
    try:
        incident = transition_incident(
            db=db,
            api_key=api_key,
            incident_id=incident_id,
            action=action,
            description=payload.description,
        )
    except IncidentLifecycleConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    return incident


@router.post("/{incident_id}/acknowledge")
def acknowledge_incident(
    incident_id: UUID,
    payload: IncidentLifecycleRequest,
    api_key: APIKey = Depends(require_scope("incidents:write")),
    db: Session = Depends(get_db),
):
    return perform_lifecycle_action(
        incident_id, "acknowledge", payload, api_key, db
    )


@router.post("/{incident_id}/lifecycle/investigate")
def start_incident_investigation(
    incident_id: UUID,
    payload: IncidentLifecycleRequest,
    api_key: APIKey = Depends(require_scope("incidents:write")),
    db: Session = Depends(get_db),
):
    return perform_lifecycle_action(
        incident_id, "investigate", payload, api_key, db
    )


@router.post("/{incident_id}/resolve")
def resolve_incident(
    incident_id: UUID,
    payload: IncidentLifecycleRequest,
    api_key: APIKey = Depends(require_scope("incidents:write")),
    db: Session = Depends(get_db),
):
    return perform_lifecycle_action(
        incident_id, "resolve", payload, api_key, db
    )


@router.post("/{incident_id}/reopen")
def reopen_incident(
    incident_id: UUID,
    payload: IncidentLifecycleRequest,
    api_key: APIKey = Depends(require_scope("incidents:write")),
    db: Session = Depends(get_db),
):
    return perform_lifecycle_action(
        incident_id, "reopen", payload, api_key, db
    )


@router.post("/{incident_id}/close")
def close_incident(
    incident_id: UUID,
    payload: IncidentLifecycleRequest,
    api_key: APIKey = Depends(require_scope("incidents:write")),
    db: Session = Depends(get_db),
):
    return perform_lifecycle_action(
        incident_id, "close", payload, api_key, db
    )


@router.get(
    "/{incident_id}/history",
    response_model=IncidentHistoryResponse,
)
def read_incident_history(
    incident_id: UUID,
    api_key: APIKey = Depends(require_scope("incidents:read")),
    db: Session = Depends(get_db),
):
    events = get_incident_history(db, api_key, incident_id)

    if events is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    return {
        "incident_id": incident_id,
        "events": events,
    }


@router.post(
    "/correlate",
    response_model=IncidentCorrelationResponse,
)
def correlate(
    payload: IncidentCorrelationRequest,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("incidents:write")),
):
    try:
        return correlate_anomalies(
            db=db,
            api_key=api_key,
            service_id=payload.service_id,
            lookback_minutes=payload.lookback_minutes,
            correlation_window_minutes=payload.correlation_window_minutes,
            min_anomalies=payload.min_anomalies,
        )

    except IncidentCorrelationConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.get(
    "",
    response_model=IncidentListResponse,
)
def list_incidents(
    status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("incidents:read")),
):
    valid_statuses = {
        "OPEN",
        "INVESTIGATING",
        "RESOLVED",
        "CLOSED",
    }

    valid_severities = {
        "LOW",
        "MEDIUM",
        "HIGH",
        "CRITICAL",
    }

    if status is not None and status not in valid_statuses:
        raise HTTPException(
            status_code=422,
            detail="Invalid incident status",
        )

    if severity is not None and severity not in valid_severities:
        raise HTTPException(
            status_code=422,
            detail="Invalid incident severity",
        )

    filters = [
        Incident.organization_id == api_key.organization_id,
    ]

    # Environment-scoped keys only see their own environment.
    if api_key.environment_id is not None:
        filters.append(
            Incident.environment_id == api_key.environment_id
        )

    if status:
        filters.append(Incident.status == status)

    if severity:
        filters.append(Incident.severity == severity)

    total = db.scalar(
        select(func.count())
        .select_from(Incident)
        .where(*filters)
    ) or 0

    incidents = db.scalars(
        select(Incident)
        .where(*filters)
        .order_by(Incident.started_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    incident_ids = [incident.id for incident in incidents]

    evidence_counts = {}

    if incident_ids:
        rows = db.execute(
            select(
                Evidence.incident_id,
                func.count(Evidence.id),
            )
            .where(
                Evidence.organization_id == api_key.organization_id,
                Evidence.incident_id.in_(incident_ids),
            )
            .group_by(Evidence.incident_id)
        ).all()

        evidence_counts = {
            incident_id: count
            for incident_id, count in rows
        }

    items = []

    for incident in incidents:
        items.append({
            "id": incident.id,
            "organization_id": incident.organization_id,
            "environment_id": incident.environment_id,
            "title": incident.title,
            "description": incident.description,
            "severity": incident.severity,
            "status": incident.status,
            "started_at": incident.started_at,
            "resolved_at": incident.resolved_at,
            "evidence_count": evidence_counts.get(incident.id, 0),
        })

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }