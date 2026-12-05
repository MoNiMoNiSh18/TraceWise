
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.resources import APIKey
from app.schemas.service_dependency import (
    ServiceDependencyCreate,
    ServiceDependencyListResponse,
    ServiceDependencyResponse,
)
from app.services.service_dependencies import (
    DependencyConflict,
    DependencyNotFound,
    create_service_dependency,
    delete_service_dependency,
    list_service_dependencies,
)


router = APIRouter(
    prefix="/dependencies",
    tags=["Service Dependencies"],
)


@router.post(
    "",
    response_model=ServiceDependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dependency(
    payload: ServiceDependencyCreate,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(
        require_scope("dependencies:write")
    ),
):
    try:
        return create_service_dependency(
            db=db,
            api_key=api_key,
            environment_id=payload.environment_id,
            source_service_id=payload.source_service_id,
            target_service_id=payload.target_service_id,
            dependency_type=payload.dependency_type,
        )

    except DependencyConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except DependencyNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.get(
    "",
    response_model=ServiceDependencyListResponse,
)
def get_dependencies(
    environment_id: UUID | None = Query(default=None),
    source_service_id: UUID | None = Query(default=None),
    target_service_id: UUID | None = Query(default=None),
    dependency_type: str | None = Query(
        default=None,
        min_length=1,
        max_length=50,
    ),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(
        require_scope("dependencies:read")
    ),
):
    try:
        return list_service_dependencies(
            db=db,
            api_key=api_key,
            environment_id=environment_id,
            source_service_id=source_service_id,
            target_service_id=target_service_id,
            dependency_type=dependency_type,
            limit=limit,
            offset=offset,
        )

    except DependencyNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )


@router.delete(
    "/{dependency_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_dependency(
    dependency_id: UUID,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(
        require_scope("dependencies:write")
    ),
):
    try:
        delete_service_dependency(
            db=db,
            api_key=api_key,
            dependency_id=dependency_id,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except DependencyNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )
