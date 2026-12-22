
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.resources import APIKey
from app.schemas.root_cause import (
    RootCauseInvestigationRequest,
    RootCauseInvestigationResponse,
)
from app.schemas.investigation_timeline import (
    InvestigationTimelineResponse,
)
from app.services.investigation_timeline import (
    get_incident_timeline,
)
from app.services.root_cause_ranking import (
    IncidentNotFound,
    InvestigationNotReady,
    investigate_incident,
    list_root_cause_candidates,
)
from app.schemas.investigation_summary import (
    InvestigationSummaryResponse,
)
from app.services.investigation_summary import (
    get_investigation_summary,
)

router = APIRouter(
    prefix="/incidents",
    tags=["Root Cause Investigation"],
)


@router.get(
    "/{incident_id}/summary",
    response_model=InvestigationSummaryResponse,
)
def get_summary(
    incident_id: UUID,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("incidents:read")),
):
    try:
        return get_investigation_summary(
            db=db,
            api_key=api_key,
            incident_id=incident_id,
        )

    except IncidentNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except InvestigationNotReady as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )


@router.post(
    "/{incident_id}/investigate",
    response_model=RootCauseInvestigationResponse,
)
def investigate(
    incident_id: UUID,
    payload: RootCauseInvestigationRequest,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("incidents:write")),
):
    try:
        return investigate_incident(
            db=db,
            api_key=api_key,
            incident_id=incident_id,
            pre_window_minutes=payload.pre_window_minutes,
            post_window_minutes=payload.post_window_minutes,
        )

    except IncidentNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except InvestigationNotReady as exc:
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
    "/{incident_id}/root-causes",
    response_model=RootCauseInvestigationResponse,
)
def get_root_causes(
    incident_id: UUID,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("incidents:read")),
):
    try:
        return list_root_cause_candidates(
            db=db,
            api_key=api_key,
            incident_id=incident_id,
        )

    except IncidentNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

@router.get(
    "/{incident_id}/timeline",
    response_model=InvestigationTimelineResponse,
)
def get_timeline(
    incident_id: UUID,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("incidents:read")),
):
    try:
        return get_incident_timeline(
            db=db,
            api_key=api_key,
            incident_id=incident_id,
        )

    except IncidentNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )