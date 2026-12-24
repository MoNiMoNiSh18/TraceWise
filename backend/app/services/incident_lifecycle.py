
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.intelligence import Incident, IncidentEvent


class IncidentLifecycleConflict(Exception):
    """Raised when an incident lifecycle transition is invalid."""


def transition_incident(
    db: Session,
    api_key,
    incident_id: UUID,
    action: str,
    description: str | None = None,
):
    incident_statement = select(Incident).where(
        Incident.id == incident_id,
        Incident.organization_id == api_key.organization_id,
    )

    if api_key.environment_id is not None:
        incident_statement = incident_statement.where(
            Incident.environment_id == api_key.environment_id
        )

    incident = db.scalar(incident_statement.with_for_update())

    if incident is None:
        return None

    previous_status = incident.status
    now = datetime.now(timezone.utc)

    event_types = {
        "acknowledge": "ACKNOWLEDGED",
        "investigate": "INVESTIGATION_STARTED",
        "resolve": "RESOLVED",
        "reopen": "REOPENED",
        "close": "CLOSED",
    }

    if action not in event_types:
        raise ValueError("Unsupported incident lifecycle action")

    if action == "acknowledge":
        if incident.status != "OPEN" or incident.acknowledged_at is not None:
            raise IncidentLifecycleConflict(
                "Only an unacknowledged OPEN incident can be acknowledged."
            )

        incident.acknowledged_at = now

    elif action == "investigate":
        if incident.status != "OPEN":
            raise IncidentLifecycleConflict(
                "Only an OPEN incident can enter investigation."
            )

        incident.status = "INVESTIGATING"

    elif action == "resolve":
        if incident.status not in ("OPEN", "INVESTIGATING"):
            raise IncidentLifecycleConflict(
                "Only OPEN or INVESTIGATING incidents can be resolved."
            )

        incident.status = "RESOLVED"
        incident.resolved_at = now

    elif action == "reopen":
        if incident.status != "RESOLVED":
            raise IncidentLifecycleConflict(
                "Only a RESOLVED incident can be reopened."
            )

        incident.status = "OPEN"
        incident.resolved_at = None
        incident.acknowledged_at = None

    elif action == "close":
        if incident.status != "RESOLVED":
            raise IncidentLifecycleConflict(
                "Only a RESOLVED incident can be closed."
            )

        incident.status = "CLOSED"

    event = IncidentEvent(
        organization_id=incident.organization_id,
        environment_id=incident.environment_id,
        incident_id=incident.id,
        event_type=event_types[action],
        previous_status=previous_status,
        new_status=incident.status,
        description=description,
        actor_api_key_id=api_key.id,
        created_at=now,
    )

    db.add(event)

    try:
        db.commit()
        db.refresh(incident)
    except Exception:
        db.rollback()
        raise

    return incident


def get_incident_history(
    db: Session,
    api_key,
    incident_id: UUID,
):
    incident_statement = select(Incident.id).where(
        Incident.id == incident_id,
        Incident.organization_id == api_key.organization_id,
    )

    if api_key.environment_id is not None:
        incident_statement = incident_statement.where(
            Incident.environment_id == api_key.environment_id
        )

    authorized_incident_id = db.scalar(incident_statement)

    if authorized_incident_id is None:
        return None

    statement = (
        select(IncidentEvent)
        .where(
            IncidentEvent.organization_id == api_key.organization_id,
            IncidentEvent.incident_id == incident_id,
        )
        .order_by(
            IncidentEvent.created_at.asc(),
            IncidentEvent.id.asc(),
        )
    )

    return list(db.scalars(statement).all())
