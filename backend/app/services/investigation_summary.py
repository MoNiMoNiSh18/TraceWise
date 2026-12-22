from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.intelligence import (
    Anomaly,
    Evidence,
    Incident,
    RootCauseCandidate,
)
from app.models.resources import APIKey, Service
from app.models.telemetry import ServiceDependency

from app.services.root_cause_ranking import (
    IncidentNotFound,
    InvestigationNotReady,
    MIN_TEMPORAL_SPAN_SECONDS,
    describe_dependency_relationship,
    RANKING_METHOD,
)


def _classify_evidence(source_type: str) -> str:
    if source_type == "ANOMALY":
        return "DIRECT"

    if source_type == "ANOMALY_CONTEXT":
        return "CONTEXTUAL"

    return "OTHER"


def _build_recommendations(
    gaps: list[dict],
    hypotheses: list[dict],
    temporal_inconclusive: bool,
    has_log_or_trace_evidence: bool,
) -> list[dict]:
    recommendations = []

    # A candidate supported only by contextual evidence needs validation.
    for hypothesis in hypotheses:
        if hypothesis["direct_evidence_count"] == 0:
            recommendations.append({
                "priority": "HIGH",
                "title": (
                    f"Validate {hypothesis['service_name']} "
                    "with direct telemetry"
                ),
                "reason": (
                    "This hypothesis currently has contextual anomaly "
                    "evidence but no direct incident anomaly evidence."
                ),
                "suggested_action": (
                    "Inspect this service's logs, metrics, and distributed "
                    "traces during the incident window. Verify whether the "
                    "service experienced errors or latency before the "
                    "impacted service."
                ),
                "related_service_id": hypothesis["service_id"],
            })

    if temporal_inconclusive:
        recommendations.append({
            "priority": "MEDIUM",
            "title": "Improve temporal resolution",
            "reason": (
                "The available anomaly timestamps are too close to establish "
                "a reliable ordering between candidate services."
            ),
            "suggested_action": (
                "Inspect timestamped spans, request errors, and metric "
                "samples at finer time resolution. Verify clock "
                "synchronization across services."
            ),
            "related_service_id": None,
        })

    if not has_log_or_trace_evidence:
        recommendations.append({
            "priority": "MEDIUM",
            "title": "Correlate logs and distributed traces",
            "reason": (
                "This investigation does not currently contain attached "
                "log or trace evidence."
            ),
            "suggested_action": (
                "Collect relevant logs and distributed trace spans for the "
                "incident time window, then correlate request IDs, "
                "error status, latency, and affected dependencies."
            ),
            "related_service_id": None,
        })

    if not recommendations:
        recommendations.append({
            "priority": "LOW",
            "title": "Validate the leading hypothesis",
            "reason": (
                "The current evidence has been summarized, but a ranked "
                "hypothesis is not proof of causation."
            ),
            "suggested_action": (
                "Review the leading candidate's supporting observations "
                "and verify the suspected failure path against runtime "
                "logs and traces."
            ),
            "related_service_id": (
                hypotheses[0]["service_id"] if hypotheses else None
            ),
        })

    return recommendations


def get_investigation_summary(
    db: Session,
    api_key: APIKey,
    incident_id: UUID,
) -> dict:
    # 1. Retrieve the incident inside the API key's permitted scope.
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

    # 2. Load evidence belonging to this incident.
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

    # 3. Load the existing ranked candidates.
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

    if not candidates:
        raise InvestigationNotReady(
            "This incident has not been investigated yet. "
            "Run the investigation endpoint first."
        )

    # 4. Load anomalies referenced by the evidence records.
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

    # 5. Load services represented by anomalies and candidates.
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

    # 6. Determine which services were directly impacted.
    direct_anomaly_ids = {
        item.source_id
        for item in evidence_items
        if item.source_type == "ANOMALY"
        and item.source_id is not None
    }

    impacted_service_ids = {
        anomaly.service_id
        for anomaly in anomalies
        if anomaly.id in direct_anomaly_ids
    }

    # 7. Load relevant dependency edges.
    dependency_service_ids = set(service_ids)
    dependency_edges = []

    if dependency_service_ids:
        dependency_edges = list(
            db.scalars(
                select(ServiceDependency).where(
                    ServiceDependency.organization_id
                    == api_key.organization_id,
                    ServiceDependency.environment_id
                    == incident.environment_id,
                    or_(
                        ServiceDependency.source_service_id.in_(
                            dependency_service_ids
                        ),
                        ServiceDependency.target_service_id.in_(
                            dependency_service_ids
                        ),
                    ),
                )
            ).all()
        )

    # 8. Build evidence lookup and observed facts.
    evidence_by_id = {
        item.id: item for item in evidence_items
    }

    observed_facts = [
        {
            "fact_type": "INCIDENT_CREATED",
            "description": incident.title,
            "timestamp": incident.started_at,
            "service_id": None,
            "service_name": None,
            "severity": incident.severity,
            "evidence_ids": [],
        }
    ]

    has_log_or_trace_evidence = False

    for evidence in evidence_items:
        anomaly = anomaly_by_id.get(evidence.source_id)

        service_id = (
            anomaly.service_id if anomaly is not None else None
        )

        service = service_by_id.get(service_id)

        source_type = evidence.source_type.upper()

        if "LOG" in source_type or "TRACE" in source_type:
            has_log_or_trace_evidence = True

        description = evidence.summary

        if anomaly is not None:
            description = (
                f"{evidence.summary} "
                f"(observed severity: {anomaly.severity})"
            )

        observed_facts.append({
            "fact_type": evidence.source_type,
            "description": description,
            "timestamp": evidence.observed_at,
            "service_id": service_id,
            "service_name": service.name if service else None,
            "severity": (
                anomaly.severity if anomaly is not None
                else (
                    evidence.payload.get("severity")
                    if evidence.payload else None
                )
            ),
            "evidence_ids": [evidence.id],
        })

    # 9. Construct a structured view of each hypothesis.
    ranked_hypotheses = []

    for candidate in candidates:
        service = service_by_id.get(candidate.service_id)

        
        candidate_evidence = []

        raw_evidence_ids = candidate.evidence_ids

        if isinstance(raw_evidence_ids, list):
            for raw_evidence_id in raw_evidence_ids:
                try:
                    evidence_id = UUID(str(raw_evidence_id))
                except (ValueError, TypeError, AttributeError):
                    continue

                evidence = evidence_by_id.get(evidence_id)

                if evidence is not None:
                    candidate_evidence.append(evidence)


        direct_count = sum(
            1 for item in candidate_evidence
            if item.source_type == "ANOMALY"
        )

        contextual_count = sum(
            1 for item in candidate_evidence
            if item.source_type == "ANOMALY_CONTEXT"
        )

        supporting_evidence = []

        for evidence in candidate_evidence:
            anomaly = anomaly_by_id.get(evidence.source_id)

            service_id = (
                anomaly.service_id if anomaly is not None else None
            )

            evidence_service = service_by_id.get(service_id)

            supporting_evidence.append({
                "evidence_id": evidence.id,
                "classification": _classify_evidence(
                    evidence.source_type
                ),
                "source_type": evidence.source_type,
                "summary": evidence.summary,
                "observed_at": evidence.observed_at,
                "service_id": service_id,
                "service_name": (
                    evidence_service.name if evidence_service else None
                ),
                "severity": (
                    anomaly.severity if anomaly is not None else None
                ),
            })

        dependency_relationship = (
            describe_dependency_relationship(
                service_id=candidate.service_id,
                impacted_service_ids=impacted_service_ids,
                dependency_edges=dependency_edges,
            )
            if candidate.service_id is not None
            else "No service relationship could be determined."
        )

        ranked_hypotheses.append({
            "candidate_id": candidate.id,
            "rank": candidate.rank,
            "service_id": candidate.service_id,
            "service_name": service.name if service else None,
            "title": candidate.title,
            "explanation": candidate.explanation,
            "heuristic_score": candidate.confidence_score,
            "evidence_count": len(supporting_evidence),
            "direct_evidence_count": direct_count,
            "contextual_evidence_count": contextual_count,
            "dependency_relationship": dependency_relationship,
            "supporting_evidence": supporting_evidence,
        })

    # 10. Identify inconclusive signals and evidence gaps.
    inconclusive_signals = []
    missing_evidence = []

    if anomalies:
        first_seen = min(
            item.detected_at for item in anomalies
        )
        last_seen = max(
            item.detected_at for item in anomalies
        )

        temporal_span = (
            last_seen - first_seen
        ).total_seconds()

        temporal_inconclusive = (
            temporal_span <= MIN_TEMPORAL_SPAN_SECONDS
        )
    else:
        temporal_inconclusive = True

    if temporal_inconclusive:
        inconclusive_signals.append(
            "Anomaly timestamps are effectively simultaneous. "
            "Temporal precedence cannot distinguish the candidates."
        )

        missing_evidence.append({
            "code": "TEMPORAL_ORDERING_INCONCLUSIVE",
            "severity": "MEDIUM",
            "description": (
                "The available anomaly timestamps do not establish "
                "which service experienced an issue first."
            ),
        })

    for hypothesis in ranked_hypotheses:
        if hypothesis["direct_evidence_count"] == 0:
            missing_evidence.append({
                "code": "NO_DIRECT_ANOMALY_EVIDENCE",
                "severity": "HIGH",
                "description": (
                    f"{hypothesis['service_name']} has contextual "
                    "anomaly observations but no direct anomaly "
                    "evidence attached to this incident."
                ),
            })

    if not has_log_or_trace_evidence:
        missing_evidence.append({
            "code": "NO_LOG_OR_TRACE_EVIDENCE_ATTACHED",
            "severity": "MEDIUM",
            "description": (
                "No log or trace evidence is attached to this "
                "investigation. This does not establish whether "
                "such telemetry exists elsewhere."
            ),
        })

    inconclusive_signals.append(
        "The configured service dependency graph describes known "
        "relationships, not verified runtime causation."
    )

    # 11. Generate recommendations from the identified gaps.
    recommended_checks = _build_recommendations(
        gaps=missing_evidence,
        hypotheses=ranked_hypotheses,
        temporal_inconclusive=temporal_inconclusive,
        has_log_or_trace_evidence=has_log_or_trace_evidence,
    )

    return {
        "incident_id": incident.id,
        "incident_title": incident.title,
        "incident_status": incident.status,
        "incident_severity": incident.severity,
        "started_at": incident.started_at,
        "investigation_status": "INVESTIGATED",
        "ranking_method": RANKING_METHOD,
        "observed_facts": observed_facts,
        "ranked_hypotheses": ranked_hypotheses,
        "inconclusive_signals": inconclusive_signals,
        "missing_evidence": missing_evidence,
        "recommended_checks": recommended_checks,
    }
