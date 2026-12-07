
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.intelligence import (
    Anomaly,
    Evidence,
    Incident,
    RootCauseCandidate,
)
from app.models.resources import APIKey, Service

from app.services.root_cause_ranking import IncidentNotFound


def get_incident_timeline(
    db: Session,
    api_key: APIKey,
    incident_id: UUID,
) -> dict:
    # 1. Retrieve the incident within the API key's permitted scope.
    incident_filters = [
        Incident.id == incident_id,
        Incident.organization_id == api_key.organization_id,
    ]

    if api_key.environment_id is not None:
        incident_filters.append(
            Incident.environment_id == api_key.environment_id
        )

    incident = db.scalar(
        select(Incident).where(*incident_filters)
    )

    if incident is None:
        raise IncidentNotFound(
            "Incident not found in the API key's permitted scope"
        )

    # 2. Load all evidence associated with this incident.
    evidence_items = list(
        db.scalars(
            select(Evidence)
            .where(
                Evidence.organization_id == api_key.organization_id,
                Evidence.incident_id == incident.id,
            )
            .order_by(
                Evidence.observed_at.asc(),
                Evidence.id.asc(),
            )
        ).all()
    )

    # 3. Find anomaly IDs referenced by evidence.
    anomaly_ids = {
        item.source_id
        for item in evidence_items
        if item.source_id is not None
        and item.source_type in {"ANOMALY", "ANOMALY_CONTEXT"}
    }

    anomalies = []

    if anomaly_ids:
        anomalies = list(
            db.scalars(
                select(Anomaly).where(
                    Anomaly.organization_id == api_key.organization_id,
                    Anomaly.environment_id == incident.environment_id,
                    Anomaly.id.in_(anomaly_ids),
                )
            ).all()
        )

    anomaly_by_id = {
        anomaly.id: anomaly for anomaly in anomalies
    }

    # 4. Load ranked root-cause candidates.
    candidates = list(
        db.scalars(
            select(RootCauseCandidate)
            .where(
                RootCauseCandidate.organization_id
                == api_key.organization_id,
                RootCauseCandidate.incident_id == incident.id,
            )
            .order_by(RootCauseCandidate.rank.asc())
        ).all()
    )

    # 5. Collect service IDs from anomalies and candidates.
    service_ids = {
        anomaly.service_id for anomaly in anomalies
    }

    service_ids.update(
        candidate.service_id
        for candidate in candidates
        if candidate.service_id is not None
    )

    services = []

    if service_ids:
        services = list(
            db.scalars(
                select(Service).where(
                    Service.organization_id == api_key.organization_id,
                    Service.environment_id == incident.environment_id,
                    Service.id.in_(service_ids),
                )
            ).all()
        )

    service_by_id = {
        service.id: service for service in services
    }

    # 6. Add incident creation as the first type of timeline event.
    events = [
        {
            "id": incident.id,
            "event_type": "INCIDENT_CREATED",
            "timestamp": incident.started_at,
            "service_id": None,
            "service_name": None,
            "severity": incident.severity,
            "source_type": None,
            "source_id": None,
            "summary": incident.title,
            "details": {
                "status": incident.status,
                "description": incident.description,
            },
        }
    ]

    # 7. Convert evidence records into chronological events.
    for evidence in evidence_items:
        anomaly = anomaly_by_id.get(evidence.source_id)

        service_id = (
            anomaly.service_id if anomaly is not None else None
        )

        service = service_by_id.get(service_id)

        details = {
            "evidence_payload": evidence.payload or {},
        }

        severity = None

        if anomaly is not None:
            severity = anomaly.severity
            details.update({
                "anomaly_type": anomaly.anomaly_type,
                "anomaly_status": anomaly.status,
                "anomaly_score": anomaly.score,
                "anomaly_details": anomaly.details or {},
            })

        elif evidence.payload:
            severity = evidence.payload.get("severity")

        events.append({
            "id": evidence.id,
            "event_type": evidence.source_type,
            "timestamp": evidence.observed_at,
            "service_id": service_id,
            "service_name": service.name if service else None,
            "severity": severity,
            "source_type": evidence.source_type,
            "source_id": evidence.source_id,
            "summary": evidence.summary,
            "details": details,
        })

    # 8. Sort all events chronologically.
    events.sort(
        key=lambda item: (
            item["timestamp"],
            item["event_type"],
            str(item["id"]),
        )
    )

    return {
        "incident_id": incident.id,
        "incident_title": incident.title,
        "incident_status": incident.status,
        "incident_severity": incident.severity,
        "started_at": incident.started_at,
        "event_count": len(events),
        "events": events,
        "candidates": candidates,
    }
