
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.resources import APIKey, Environment, Service
from app.models.telemetry import ServiceDependency


class DependencyNotFound(Exception):
    """Dependency or permitted resource was not found."""


class DependencyConflict(Exception):
    """Dependency conflicts with an existing relationship."""


def validate_environment_access(
    db: Session,
    api_key: APIKey,
    environment_id: UUID,
) -> Environment:
    # Environment-scoped keys cannot cross environments.
    if (
        api_key.environment_id is not None
        and api_key.environment_id != environment_id
    ):
        raise DependencyNotFound(
            "Environment not found in the API key's permitted scope"
        )

    environment = db.scalar(
        select(Environment).where(
            Environment.id == environment_id,
            Environment.organization_id == api_key.organization_id,
        )
    )

    if environment is None:
        raise DependencyNotFound(
            "Environment not found in the API key's permitted scope"
        )

    return environment


def validate_dependency_services(
    db: Session,
    api_key: APIKey,
    environment_id: UUID,
    source_service_id: UUID,
    target_service_id: UUID,
):
    if source_service_id == target_service_id:
        raise ValueError("A service cannot depend on itself")

    services = db.scalars(
        select(Service).where(
            Service.organization_id == api_key.organization_id,
            Service.environment_id == environment_id,
            Service.id.in_([
                source_service_id,
                target_service_id,
            ]),
        )
    ).all()

    service_ids = {service.id for service in services}

    if len(service_ids) != 2:
        raise DependencyNotFound(
            "One or more services were not found in the permitted environment"
        )


def create_service_dependency(
    db: Session,
    api_key: APIKey,
    environment_id: UUID,
    source_service_id: UUID,
    target_service_id: UUID,
    dependency_type: str = "calls",
) -> ServiceDependency:

    validate_environment_access(
        db,
        api_key,
        environment_id,
    )

    validate_dependency_services(
        db,
        api_key,
        environment_id,
        source_service_id,
        target_service_id,
    )

    existing = db.scalar(
        select(ServiceDependency).where(
            ServiceDependency.organization_id
            == api_key.organization_id,
            ServiceDependency.environment_id == environment_id,
            ServiceDependency.source_service_id == source_service_id,
            ServiceDependency.target_service_id == target_service_id,
        )
    )

    if existing is not None:
        raise DependencyConflict(
            "This service dependency already exists"
        )

    dependency = ServiceDependency(
        organization_id=api_key.organization_id,
        environment_id=environment_id,
        source_service_id=source_service_id,
        target_service_id=target_service_id,
        dependency_type=dependency_type,
    )

    try:
        db.add(dependency)
        db.commit()
        db.refresh(dependency)

        return dependency

    except IntegrityError as exc:
        db.rollback()

        raise DependencyConflict(
            "Dependency already exists or violates a database constraint"
        ) from exc

    except Exception:
        db.rollback()
        raise


def list_service_dependencies(
    db: Session,
    api_key: APIKey,
    environment_id: UUID | None = None,
    source_service_id: UUID | None = None,
    target_service_id: UUID | None = None,
    dependency_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    filters = [
        ServiceDependency.organization_id == api_key.organization_id,
    ]

    # Environment-scoped keys always receive an environment filter.
    if api_key.environment_id is not None:
        if (
            environment_id is not None
            and environment_id != api_key.environment_id
        ):
            raise DependencyNotFound(
                "Environment not found in the API key's permitted scope"
            )

        filters.append(
            ServiceDependency.environment_id == api_key.environment_id
        )

    elif environment_id is not None:
        validate_environment_access(
            db,
            api_key,
            environment_id,
        )

        filters.append(
            ServiceDependency.environment_id == environment_id
        )

    if source_service_id is not None:
        filters.append(
            ServiceDependency.source_service_id == source_service_id
        )

    if target_service_id is not None:
        filters.append(
            ServiceDependency.target_service_id == target_service_id
        )

    if dependency_type is not None:
        filters.append(
            ServiceDependency.dependency_type == dependency_type
        )

    total = db.scalar(
        select(func.count())
        .select_from(ServiceDependency)
        .where(*filters)
    ) or 0

    items = db.scalars(
        select(ServiceDependency)
        .where(*filters)
        .order_by(
            ServiceDependency.discovered_at.desc(),
            ServiceDependency.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }


def delete_service_dependency(
    db: Session,
    api_key: APIKey,
    dependency_id: UUID,
):
    filters = [
        ServiceDependency.id == dependency_id,
        ServiceDependency.organization_id == api_key.organization_id,
    ]

    if api_key.environment_id is not None:
        filters.append(
            ServiceDependency.environment_id == api_key.environment_id
        )

    dependency = db.scalar(
        select(ServiceDependency).where(*filters)
    )

    if dependency is None:
        raise DependencyNotFound(
            "Dependency not found in the API key's permitted scope"
        )

    try:
        db.delete(dependency)
        db.commit()

    except Exception:
        db.rollback()
        raise
