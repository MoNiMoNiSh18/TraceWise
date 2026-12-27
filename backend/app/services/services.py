from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.resources import APIKey, Environment, Service


class ServiceNotFound(Exception):
    """Service or environment was not found in the permitted scope."""


def list_services(
    db: Session,
    api_key: APIKey,
    environment_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
):
    filters = [
        Service.organization_id == api_key.organization_id,
    ]

    # Environment-scoped keys must never cross environments.
    if api_key.environment_id is not None:
        if (
            environment_id is not None
            and environment_id != api_key.environment_id
        ):
            raise ServiceNotFound(
                "Environment not found in the API key's permitted scope"
            )

        filters.append(
            Service.environment_id == api_key.environment_id
        )

    # Organization-wide keys may optionally select an environment.
    elif environment_id is not None:
        environment = db.scalar(
            select(Environment).where(
                Environment.id == environment_id,
                Environment.organization_id == api_key.organization_id,
            )
        )

        if environment is None:
            raise ServiceNotFound(
                "Environment not found in the API key's permitted scope"
            )

        filters.append(
            Service.environment_id == environment_id
        )

    total = db.scalar(
        select(func.count())
        .select_from(Service)
        .where(*filters)
    ) or 0

    items = db.scalars(
        select(Service)
        .where(*filters)
        .order_by(Service.name.asc(), Service.id.asc())
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }