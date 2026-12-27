from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.resources import APIKey
from app.schemas.service import ServiceListResponse
from app.services.services import ServiceNotFound, list_services


router = APIRouter(
    prefix="/services",
    tags=["Services"],
)


@router.get(
    "",
    response_model=ServiceListResponse,
)
def get_services(
    environment_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(
        require_scope("services:read")
    ),
):
    try:
        return list_services(
            db=db,
            api_key=api_key,
            environment_id=environment_id,
            limit=limit,
            offset=offset,
        )

    except ServiceNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )