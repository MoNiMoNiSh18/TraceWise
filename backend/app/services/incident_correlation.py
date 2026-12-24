from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.intelligence import Anomaly, Evidence, Incident, IncidentEvent
from app.services.ingestion import resolve_authorized_service


SEVERITY_RANK = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


class IncidentCorrelationConflict(Exception):
    """Raised when concurrent correlation conflicts with database constraints."""


def group_anomalies(anomalies, correlation_window_minutes: int):
    """
    Group anomalies by time proximity.

    Each group is measured from its first anomaly, preventing
    unlimited gap-chaining.
    """

    if not anomalies:
        return []

    window = timedelta(minutes=correlation_window_minutes)

    groups = []
    current_group = []

    for anomaly in anomalies:
        if not current_group:
            current_group.append(anomaly)
            continue

        elapsed = anomaly.detected_at - current_group[0].detected_at

        if elapsed <= window:
            current_group.append(anomaly)
        else:
            groups.append(current_group)
            current_group = [anomaly]

    if current_group:
        groups.append(current_group)

    return groups


def correlate_anomalies(
    db: Session,
    api_key,
    service_id,
    lookback_minutes: int = 60,
    correlation_window_minutes: int = 10,
    min_anomalies: int = 2,
):
    if lookback_minutes < correlation_window_minutes:
        raise ValueError(
            "Lookback period must be greater than or equal "
            "to the correlation window"
        )

    if min_anomalies < 2:
        raise ValueError("At least two anomalies are required")

    service = resolve_authorized_service(
        db,
        api_key,
        service_id,
    )

    now = datetime.now(timezone.utc)
    lookback_start = now - timedelta(minutes=lookback_minutes)

    # Lock eligible anomaly rows until this transaction completes.
    # SKIP LOCKED helps concurrent requests avoid processing
    # the same anomalies simultaneously.
    statement = (
        select(Anomaly)
        .where(
            Anomaly.organization_id == api_key.organization_id,
            Anomaly.environment_id == service.environment_id,
            Anomaly.service_id == service.id,
            Anomaly.status == "OPEN",
            Anomaly.detected_at >= lookback_start,
            Anomaly.detected_at <= now,
        )
        .order_by(
            Anomaly.detected_at.asc(),
            Anomaly.id.asc(),
        )
        .with_for_update(skip_locked=True)
    )

    anomalies = list(db.scalars(statement).all())

    if not anomalies:
        return {
            "created": 0,
            "skipped_insufficient_anomalies": 0,
            "skipped_already_correlated": 0,
            "incidents": [],
        }

    anomaly_ids = [anomaly.id for anomaly in anomalies]

    # Exclude anomalies that already have an incident association.
    linked_ids = set(
        db.scalars(
            select(Evidence.source_id).where(
                Evidence.organization_id == api_key.organization_id,
                Evidence.source_type == "ANOMALY",
                Evidence.source_id.in_(anomaly_ids),
            )
        ).all()
    )

    eligible_anomalies = [
        anomaly
        for anomaly in anomalies
        if anomaly.id not in linked_ids
    ]

    groups = group_anomalies(
        eligible_anomalies,
        correlation_window_minutes,
    )

    created_incidents = []
    skipped_insufficient = 0

    try:
        for group in groups:
            if len(group) < min_anomalies:
                skipped_insufficient += 1
                continue

            highest_severity = max(
                (anomaly.severity for anomaly in group),
                key=lambda severity: SEVERITY_RANK[severity],
            )

            incident = Incident(
                organization_id=api_key.organization_id,
                environment_id=service.environment_id,
                title=(
                    f"{service.name}: "
                    f"{len(group)} correlated anomalies"
                ),
                description=(
                    f"{len(group)} open anomalies were observed within "
                    f"a {correlation_window_minutes}-minute correlation "
                    f"window for service {service.name}. "
                    "Temporal correlation does not establish a shared "
                    "root cause."
                ),
                severity=highest_severity,
                status="OPEN",
                started_at=group[0].detected_at,
            )

            db.add(incident)

            # Obtain the incident ID before inserting evidence.
            db.flush()
            db.add(
                IncidentEvent(
                    organization_id=api_key.organization_id,
                    environment_id=service.environment_id,
                    incident_id=incident.id,
                    event_type="INCIDENT_CREATED",
                    previous_status=None,
                    new_status="OPEN",
                    description="Incident created by anomaly correlation.",
                    actor_api_key_id=api_key.id,
                )
            )

            evidence_records = []

            for anomaly in group:
                evidence_records.append(
                    Evidence(
                        organization_id=api_key.organization_id,
                        incident_id=incident.id,
                        source_type="ANOMALY",
                        source_id=anomaly.id,
                        summary=anomaly.summary,
                        observed_at=anomaly.detected_at,
                        payload={
                            "service_id": str(service.id),
                            "anomaly_type": anomaly.anomaly_type,
                            "severity": anomaly.severity,
                            "score": anomaly.score,
                            "details": anomaly.details or {},
                        },
                    )
                )

            db.add_all(evidence_records)

            created_incidents.append({
                "id": incident.id,
                "organization_id": incident.organization_id,
                "environment_id": incident.environment_id,
                "title": incident.title,
                "description": incident.description,
                "severity": incident.severity,
                "status": incident.status,
                "started_at": incident.started_at,
                "resolved_at": incident.resolved_at,
                "evidence_count": len(evidence_records),
                "acknowledged_at": incident.acknowledged_at,
            })

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise IncidentCorrelationConflict(
            "Incident correlation conflicted with an existing "
            "anomaly association. Retry the request."
        ) from exc

    except Exception:
        db.rollback()
        raise

    return {
        "created": len(created_incidents),
        "skipped_insufficient_anomalies": skipped_insufficient,
        "skipped_already_correlated": len(linked_ids),
        "incidents": created_incidents,
    }