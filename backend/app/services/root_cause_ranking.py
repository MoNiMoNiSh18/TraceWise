import pytest

from types import SimpleNamespace
from collections import defaultdict
from datetime import timedelta
from uuid import UUID
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models.intelligence import (
    Anomaly,
    Evidence,
    Incident,
    RootCauseCandidate,
)
from app.models.resources import APIKey, Service
from app.models.telemetry import ServiceDependency


SEVERITY_RANK = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

RANKING_WEIGHTS = {
    "temporal_precedence": 0.25,
    "dependency_relevance": 0.35,
    "anomaly_severity": 0.25,
    "evidence_coverage": 0.15,
}

RANKING_METHOD = "deterministic_weighted_heuristic_v2"

MIN_TEMPORAL_SPAN_SECONDS = 1.0

CONTEXT_EVIDENCE_WEIGHT = 0.5


class IncidentNotFound(Exception):
    """Incident is outside the API key's permitted scope."""


class InvestigationNotReady(Exception):
    """Incident has insufficient evidence to investigate."""

def make_anomaly(detected_at, severity="HIGH"):
    return SimpleNamespace(
        id=uuid4(),
        detected_at=detected_at,
        severity=severity,
    )

def calculate_candidate_factors(
    anomalies: list[Anomaly],
    global_first_seen,
    global_last_seen,
    impacted_service_ids: set[UUID],
    dependency_edges: list[ServiceDependency],
    service_id: UUID,
    direct_anomaly_ids: set[UUID] | None = None,
) -> dict[str, float]:
    """Calculate four normalized evidence factors for one service.

    When direct_anomaly_ids is omitted, all supplied anomalies are
    treated as direct evidence for backward compatibility.
    """

    if not anomalies:
        raise ValueError("At least one anomaly is required")

    first_seen = min(item.detected_at for item in anomalies)

    span_seconds = max(
        (global_last_seen - global_first_seen).total_seconds(),
        0.0,
    )

    # Temporal precedence is neutral when timestamps are effectively
    # simultaneous. It must not artificially favor every candidate.
    if span_seconds <= MIN_TEMPORAL_SPAN_SECONDS:
        temporal_score = 0.5
    else:
        elapsed = max(
            (first_seen - global_first_seen).total_seconds(),
            0.0,
        )

        temporal_score = max(
            0.0,
            min(1.0, 1.0 - elapsed / span_seconds),
        )

    severity_score = max(
        SEVERITY_RANK.get(item.severity, 1) / 4.0
        for item in anomalies
    )

    # Count direct evidence fully and contextual evidence at half weight.
    if direct_anomaly_ids is None:
        effective_evidence_count = float(len(anomalies))
    else:
        direct_count = sum(
            1 for item in anomalies
            if item.id in direct_anomaly_ids
        )
        contextual_count = len(anomalies) - direct_count

        effective_evidence_count = (
            direct_count
            + contextual_count * CONTEXT_EVIDENCE_WEIGHT
        )

    evidence_score = min(effective_evidence_count / 3.0, 1.0)

    # TraceWise convention:
    # source service -> target service means source calls target.

    is_called_dependency = any(
        edge.source_service_id in impacted_service_ids
        and edge.target_service_id == service_id
        for edge in dependency_edges
    )

    is_dependent_caller = any(
        edge.target_service_id in impacted_service_ids
        and edge.source_service_id == service_id
        for edge in dependency_edges
    )

    if is_called_dependency:
        dependency_score = 1.0
    elif is_dependent_caller:
        dependency_score = 0.6
    elif service_id in impacted_service_ids:
        dependency_score = 0.5
    else:
        dependency_score = 0.4
    return {
        "temporal_precedence": round(temporal_score, 4),
        "dependency_relevance": round(dependency_score, 4),
        "anomaly_severity": round(severity_score, 4),
        "evidence_coverage": round(evidence_score, 4),
    }

def describe_dependency_relationship(
    service_id: UUID,
    impacted_service_ids: set[UUID],
    dependency_edges: list[ServiceDependency],
) -> str:
    """Describe the candidate's relationship to impacted services."""

    if service_id in impacted_service_ids:
        return "This service has direct anomaly evidence in the incident."

    is_called_dependency = any(
        edge.source_service_id in impacted_service_ids
        and edge.target_service_id == service_id
        for edge in dependency_edges
    )

    is_dependent_caller = any(
        edge.target_service_id in impacted_service_ids
        and edge.source_service_id == service_id
        for edge in dependency_edges
    )

    if is_called_dependency:
        return (
            "This service is called by an incident-impacted service "
            "in the configured dependency graph."
        )

    if is_dependent_caller:
        return (
            "This service calls an incident-impacted service "
            "in the configured dependency graph."
        )

    return "No direct dependency relationship was identified."

def calculate_candidate_score(
    factors: dict[str, float],
) -> float:
    """Calculate a weighted score; this is not a causal probability."""

    return round(
        sum(
            factors[name] * weight
            for name, weight in RANKING_WEIGHTS.items()
        ),
        4,
    )


def _investigate_incident(
    db: Session,
    api_key: APIKey,
    incident_id: UUID,
    pre_window_minutes: int = 10,
    post_window_minutes: int = 30,
) -> dict:
    if pre_window_minutes < 0 or post_window_minutes < 0:
        raise ValueError("Investigation windows cannot be negative")

    # 1. Load the incident within the API key's tenant/environment.
    incident_filters = [
        Incident.id == incident_id,
        Incident.organization_id == api_key.organization_id,
    ]

    if api_key.environment_id is not None:
        incident_filters.append(
            Incident.environment_id == api_key.environment_id
        )

    incident = db.scalar(
        select(Incident)
        .where(*incident_filters)
        .with_for_update()
    )

    if incident is None:
        raise IncidentNotFound(
            "Incident not found in the API key's permitted scope"
        )

    # 2. Load the incident's original evidence.
    existing_evidence = list(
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

    original_anomaly_ids = {
        item.source_id
        for item in existing_evidence
        if item.source_type == "ANOMALY"
        and item.source_id is not None
    }

    if not original_anomaly_ids:
        raise InvestigationNotReady(
            "The incident has no original anomaly evidence"
        )

    original_anomalies = list(
        db.scalars(
            select(Anomaly).where(
                Anomaly.organization_id == api_key.organization_id,
                Anomaly.environment_id == incident.environment_id,
                Anomaly.id.in_(original_anomaly_ids),
            )
        ).all()
    )

    impacted_service_ids = {
        item.service_id for item in original_anomalies
    }

    if not impacted_service_ids:
        raise InvestigationNotReady(
            "The incident's anomaly evidence is no longer available"
        )

    # 3. Find direct dependency neighbors in this environment.
    dependency_edges = list(
        db.scalars(
            select(ServiceDependency).where(
                ServiceDependency.organization_id
                == api_key.organization_id,
                ServiceDependency.environment_id
                == incident.environment_id,
                or_(
                    ServiceDependency.source_service_id.in_(
                        impacted_service_ids
                    ),
                    ServiceDependency.target_service_id.in_(
                        impacted_service_ids
                    ),
                ),
            )
        ).all()
    )

    candidate_service_ids = set(impacted_service_ids)

    for edge in dependency_edges:
        candidate_service_ids.add(edge.source_service_id)
        candidate_service_ids.add(edge.target_service_id)

    # 4. Load nearby anomalies around the incident start.
    window_start = incident.started_at - timedelta(
        minutes=pre_window_minutes
    )
    window_end = incident.started_at + timedelta(
        minutes=post_window_minutes
    )

    related_anomalies = list(
        db.scalars(
            select(Anomaly)
            .where(
                Anomaly.organization_id == api_key.organization_id,
                Anomaly.environment_id == incident.environment_id,
                Anomaly.service_id.in_(candidate_service_ids),
                or_(
                    Anomaly.detected_at.between(
                        window_start,
                        window_end,
                    ),
                    Anomaly.id.in_(original_anomaly_ids),
                ),
            )
            .order_by(
                Anomaly.detected_at.asc(),
                Anomaly.id.asc(),
            )
        ).all()
    )

    if not related_anomalies:
        raise InvestigationNotReady(
            "No usable anomaly observations were found"
        )

    # 5. Reuse existing evidence. Attach nearby connected-service
    # anomalies as contextual evidence, not as original incident evidence.
    evidence_by_anomaly_id = {}

    for item in existing_evidence:
        if (
            item.source_id is not None
            and item.source_type in {"ANOMALY", "ANOMALY_CONTEXT"}
        ):
            evidence_by_anomaly_id.setdefault(
                item.source_id,
                item,
            )

    new_context_evidence = []

    for anomaly in related_anomalies:
        if anomaly.id in evidence_by_anomaly_id:
            continue

        context = Evidence(
            organization_id=api_key.organization_id,
            incident_id=incident.id,
            source_type="ANOMALY_CONTEXT",
            source_id=anomaly.id,
            summary=anomaly.summary,
            observed_at=anomaly.detected_at,
            payload={
                "service_id": str(anomaly.service_id),
                "anomaly_type": anomaly.anomaly_type,
                "severity": anomaly.severity,
                "score": anomaly.score,
                "details": anomaly.details or {},
                "context_only": True,
            },
        )

        new_context_evidence.append(context)
        evidence_by_anomaly_id[anomaly.id] = context

    if new_context_evidence:
        db.add_all(new_context_evidence)
        db.flush()

    # 6. Group observations by service.
    anomalies_by_service = defaultdict(list)

    for anomaly in related_anomalies:
        anomalies_by_service[anomaly.service_id].append(anomaly)

    services = list(
        db.scalars(
            select(Service).where(
                Service.organization_id == api_key.organization_id,
                Service.environment_id == incident.environment_id,
                Service.id.in_(list(anomalies_by_service.keys())),
            )
        ).all()
    )

    service_by_id = {
        service.id: service for service in services
    }

    global_first_seen = min(
        item.detected_at for item in related_anomalies
    )
    global_last_seen = max(
        item.detected_at for item in related_anomalies
    )

    # 7. Calculate each service's score and explanation.
    ranked = []

    for service_id, service_anomalies in anomalies_by_service.items():
        service = service_by_id.get(service_id)

        if service is None:
            continue

        factors = calculate_candidate_factors(
            anomalies=service_anomalies,
            global_first_seen=global_first_seen,
            global_last_seen=global_last_seen,
            impacted_service_ids=impacted_service_ids,
            dependency_edges=dependency_edges,
            service_id=service_id,
            direct_anomaly_ids=original_anomaly_ids,
        )

        score = calculate_candidate_score(factors)

        evidence_ids = sorted(
            str(evidence_by_anomaly_id[item.id].id)
            for item in service_anomalies
            if item.id in evidence_by_anomaly_id
        )

        first_seen = min(
            item.detected_at for item in service_anomalies
        )

        highest_severity = max(
            service_anomalies,
            key=lambda item: SEVERITY_RANK.get(item.severity, 1),
        ).severity

        direct_count = sum(
            1 for item in service_anomalies
            if item.id in original_anomaly_ids
        )

        context_count = len(service_anomalies) - direct_count

        dependency_description = describe_dependency_relationship(
            service_id=service_id,
            impacted_service_ids=impacted_service_ids,
            dependency_edges=dependency_edges,
        )

        temporal_span_seconds = (
            global_last_seen - global_first_seen
        ).total_seconds()

        if temporal_span_seconds <= MIN_TEMPORAL_SPAN_SECONDS:
            temporal_description = (
                "Anomaly timestamps are effectively simultaneous. "
                "Temporal precedence is neutral and cannot distinguish "
                "this candidate from other services."
            )
        else:
            temporal_description = (
                f"Its earliest related anomaly was detected at "
                f"{first_seen.isoformat()}."
            )

        evidence_description = (
            f"Evidence consists of {direct_count} direct incident anomaly(s) "
            f"and {context_count} contextual anomaly observation(s)."
        )

        limitations = [
            "The configured dependency graph does not prove runtime causation."
        ]

        if direct_count == 0:
            limitations.append(
                "This candidate is supported only by contextual evidence."
            )

        if temporal_span_seconds <= MIN_TEMPORAL_SPAN_SECONDS:
            limitations.append(
                "Temporal ordering is inconclusive for this investigation."
            )

        explanation = (
            f"{service.name} is a ranked root-cause hypothesis. "
            f"{dependency_description} "
            f"{temporal_description} "
            f"Its highest observed severity was {highest_severity}. "
            f"{evidence_description} "
            f"Factor scores: temporal precedence "
            f"{factors['temporal_precedence']:.2f}, "
            f"dependency relevance "
            f"{factors['dependency_relevance']:.2f}, "
            f"anomaly severity "
            f"{factors['anomaly_severity']:.2f}, "
            f"evidence coverage "
            f"{factors['evidence_coverage']:.2f}. "
            f"Limitations: {' '.join(limitations)} "
            "The weighted score is a heuristic, not a causal probability."
        )

        ranked.append({
            "service_id": service_id,
            "service_name": service.name,
            "score": score,
            "evidence_ids": evidence_ids,
            "explanation": explanation,
            "first_seen": first_seen,
        })

    ranked.sort(
        key=lambda item: (
            -item["score"],
            item["first_seen"],
            str(item["service_id"]),
        )
    )

    if not ranked:
        raise InvestigationNotReady(
            "No candidate services with anomaly evidence were found"
        )

    # 8. Replace the previous ranking for this incident.
       # 8. Replace the previous ranking for this incident.
    # The public service wrapper owns the transaction.
    db.execute(
        delete(RootCauseCandidate).where(
            RootCauseCandidate.organization_id
            == api_key.organization_id,
            RootCauseCandidate.incident_id == incident.id,
        )
    )

    candidates = []

    for rank, item in enumerate(ranked, start=1):
        candidate = RootCauseCandidate(
            organization_id=api_key.organization_id,
            incident_id=incident.id,
            service_id=item["service_id"],
            title=f"Potential root cause: {item['service_name']}",
            explanation=item["explanation"],
            confidence_score=item["score"],
            rank=rank,
            evidence_ids=item["evidence_ids"],
        )

        db.add(candidate)
        candidates.append(candidate)

    # Ensure candidate inserts succeed before returning.
    db.flush()

    return {
        "incident_id": incident.id,
        "candidate_count": len(candidates),
        "ranking_method": RANKING_METHOD,
        "candidates": candidates,
    }

def investigate_incident(
    db: Session,
    api_key: APIKey,
    incident_id: UUID,
    pre_window_minutes: int = 10,
    post_window_minutes: int = 30,
) -> dict:
    """Run an investigation as one atomic database transaction."""

    try:
        result = _investigate_incident(
            db=db,
            api_key=api_key,
            incident_id=incident_id,
            pre_window_minutes=pre_window_minutes,
            post_window_minutes=post_window_minutes,
        )

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise

def list_root_cause_candidates(
    db: Session,
    api_key: APIKey,
    incident_id: UUID,
) -> dict:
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

    return {
        "incident_id": incident.id,
        "candidate_count": len(candidates),
        "ranking_method": RANKING_METHOD,
        "candidates": candidates,
    }

def test_evidence_coverage_is_capped_at_one():
    now = datetime.now(timezone.utc)

    anomalies = [
        SimpleNamespace(
            id=uuid4(),
            detected_at=now,
            severity="HIGH",
        )
        for _ in range(5)
    ]

    factors = calculate_candidate_factors(
        anomalies=anomalies,
        global_first_seen=now,
        global_last_seen=now,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
        direct_anomaly_ids={item.id for item in anomalies},
    )

    assert factors["evidence_coverage"] == 1.0

def test_context_only_evidence_receives_half_weight():
    now = datetime.now(timezone.utc)

    anomaly = SimpleNamespace(
        id=uuid4(),
        detected_at=now,
        severity="HIGH",
    )

    factors = calculate_candidate_factors(
        anomalies=[anomaly],
        global_first_seen=now,
        global_last_seen=now,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
        direct_anomaly_ids=set(),
    )

    assert factors["evidence_coverage"] == 0.1667

def test_temporal_score_is_neutral_at_minimum_span_threshold():
    from app.services.root_cause_ranking import (
        MIN_TEMPORAL_SPAN_SECONDS,
    )

    start = datetime.now(timezone.utc)
    end = start + timedelta(
        seconds=MIN_TEMPORAL_SPAN_SECONDS
    )

    factors = calculate_candidate_factors(
        anomalies=[make_anomaly(start)],
        global_first_seen=start,
        global_last_seen=end,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
    )

    assert factors["temporal_precedence"] == 0.5


def test_candidate_factors_reject_empty_anomalies():
    now = datetime.now(timezone.utc)

    with pytest.raises(
        ValueError,
        match="At least one anomaly is required",
    ):
        calculate_candidate_factors(
            anomalies=[],
            global_first_seen=now,
            global_last_seen=now,
            impacted_service_ids=set(),
            dependency_edges=[],
            service_id=uuid4(),
        )


def test_dependency_description_identifies_dependent_caller():
    impacted_id = uuid4()
    caller_id = uuid4()

    dependency = SimpleNamespace(
        source_service_id=caller_id,
        target_service_id=impacted_id,
    )

    description = describe_dependency_relationship(
        service_id=caller_id,
        impacted_service_ids={impacted_id},
        dependency_edges=[dependency],
    )

    assert "calls an incident-impacted service" in description

def test_impacted_called_dependency_receives_dependency_score():
    root_id = uuid4()
    impacted_id = uuid4()

    dependency = SimpleNamespace(
        source_service_id=impacted_id,
        target_service_id=root_id,
    )

    anomaly = SimpleNamespace(
        id=uuid4(),
        detected_at=datetime.now(timezone.utc),
        severity="HIGH",
    )

    factors = calculate_candidate_factors(
        anomalies=[anomaly],
        global_first_seen=anomaly.detected_at,
        global_last_seen=anomaly.detected_at,
        impacted_service_ids={root_id, impacted_id},
        dependency_edges=[dependency],
        service_id=root_id,
        direct_anomaly_ids={anomaly.id},
    )

    assert factors["dependency_relevance"] == 1.0