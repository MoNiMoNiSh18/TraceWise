
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.intelligence import (
    Anomaly,
    Evidence,
    Incident,
    IncidentEvent,
)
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
    correlation_window = timedelta(minutes=correlation_window_minutes)

    try:
        # Serialize correlation requests for this service.
        # This also protects the case where two requests would otherwise
        # create separate incidents from different anomaly rows.
        db.refresh(service, with_for_update=True)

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
            .with_for_update()
        )

        anomalies = list(db.scalars(statement).all())

        if not anomalies:
            db.commit()
            return {
                "created": 0,
                "attached": 0,
                "skipped_insufficient_anomalies": 0,
                "skipped_already_correlated": 0,
                "incidents": [],
            }

        anomaly_ids = [anomaly.id for anomaly in anomalies]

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

        # Find existing active incidents associated with this service.
        # The service relationship is inferred through anomaly evidence.
        candidate_incident_ids = []

        if eligible_anomalies:
            candidate_incident_ids = list(
                db.scalars(
                    select(Incident.id)
                    .join(
                        Evidence,
                        Evidence.incident_id == Incident.id,
                    )
                    .join(
                        Anomaly,
                        Anomaly.id == Evidence.source_id,
                    )
                    .where(
                        Incident.organization_id == api_key.organization_id,
                        Incident.environment_id == service.environment_id,
                        Incident.status.in_(["OPEN", "INVESTIGATING"]),
                        Evidence.organization_id == api_key.organization_id,
                        Evidence.source_type == "ANOMALY",
                        Anomaly.organization_id == api_key.organization_id,
                        Anomaly.environment_id == service.environment_id,
                        Anomaly.service_id == service.id,
                    )
                    .distinct()
                ).all()
            )

        # Lock candidate incidents before deciding whether to attach evidence.
        existing_incidents = []

        if candidate_incident_ids:
            existing_incidents = list(
                db.scalars(
                    select(Incident)
                    .where(
                        Incident.id.in_(candidate_incident_ids),
                        Incident.organization_id == api_key.organization_id,
                        Incident.environment_id == service.environment_id,
                        Incident.status.in_(["OPEN", "INVESTIGATING"]),
                    )
                    .order_by(Incident.started_at.asc())
                    .with_for_update()
                ).all()
            )

        existing_incident_ids = [
            incident.id for incident in existing_incidents
        ]

        existing_anomaly_counts = {}
        existing_evidence_counts = {}

        if existing_incident_ids:
            anomaly_count_rows = db.execute(
                select(
                    Evidence.incident_id,
                    func.count(Evidence.id),
                )
                .where(
                    Evidence.organization_id == api_key.organization_id,
                    Evidence.incident_id.in_(existing_incident_ids),
                    Evidence.source_type == "ANOMALY",
                )
                .group_by(Evidence.incident_id)
            ).all()

            existing_anomaly_counts = {
                incident_id: count
                for incident_id, count in anomaly_count_rows
            }

            evidence_count_rows = db.execute(
                select(
                    Evidence.incident_id,
                    func.count(Evidence.id),
                )
                .where(
                    Evidence.organization_id == api_key.organization_id,
                    Evidence.incident_id.in_(existing_incident_ids),
                )
                .group_by(Evidence.incident_id)
            ).all()

            existing_evidence_counts = {
                incident_id: count
                for incident_id, count in evidence_count_rows
            }

        created_incidents = []
        attached_count = 0
        created_count = 0
        skipped_insufficient = 0

        def build_evidence(anomaly, incident_id):
            return Evidence(
                organization_id=api_key.organization_id,
                incident_id=incident_id,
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

        for group in groups:
            group_start = group[0].detected_at
            group_end = group[-1].detected_at

            # An anomaly group can be attached to an existing incident
            # even when it contains only one anomaly.
            matching_incident = None

            possible_matches = []

            for incident in existing_incidents:
                # Only extend the original incident correlation window.
                # Late-arriving anomalies before incident.started_at are
                # deliberately not merged by this rule.
                window_end = incident.started_at + correlation_window

                if (
                    group_start >= incident.started_at
                    and group_end <= window_end
                ):
                    distance = abs(
                        (group_start - incident.started_at).total_seconds()
                    )
                    possible_matches.append((distance, incident))

            if possible_matches:
                possible_matches.sort(key=lambda item: item[0])
                matching_incident = possible_matches[0][1]

            if matching_incident is not None:
                incident = matching_incident

                db.add_all(
                    build_evidence(anomaly, incident.id)
                    for anomaly in group
                )

                current_count = existing_anomaly_counts.get(
                    incident.id, 0
                )
                new_count = current_count + len(group)

                incident.title = (
                    f"{service.name}: {new_count} correlated anomalies"
                )

                highest_new_severity = max(
                    (anomaly.severity for anomaly in group),
                    key=lambda severity: SEVERITY_RANK[severity],
                )

                if (
                    SEVERITY_RANK[highest_new_severity]
                    > SEVERITY_RANK[incident.severity]
                ):
                    incident.severity = highest_new_severity

                existing_anomaly_counts[incident.id] = new_count
                existing_evidence_counts[incident.id] = (
                    existing_evidence_counts.get(incident.id, 0)
                    + len(group)
                )

                attached_count += len(group)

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
                    "acknowledged_at": incident.acknowledged_at,
                    "evidence_count": existing_evidence_counts[incident.id],
                })
                
                continue

            # No eligible existing incident: a new incident still needs
            # the configured minimum number of anomalies.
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
                started_at=group_start,
            )

            db.add(incident)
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

            evidence_records = [
                build_evidence(anomaly, incident.id)
                for anomaly in group
            ]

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
                "acknowledged_at": incident.acknowledged_at,
                "evidence_count": len(evidence_records),
            })
            created_count += 1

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
    "created": created_count,
    "attached": attached_count,
    "skipped_insufficient_anomalies": skipped_insufficient,
    "skipped_already_correlated": len(linked_ids),
    "incidents": created_incidents,
}
