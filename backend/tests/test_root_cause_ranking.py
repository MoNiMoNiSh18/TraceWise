
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.services.root_cause_ranking import (
    calculate_candidate_factors,
    calculate_candidate_score,
)


def make_anomaly(detected_at, severity="HIGH"):
    return SimpleNamespace(
        detected_at=detected_at,
        severity=severity,
    )


def test_called_dependency_gets_highest_dependency_relevance():
    payment_id = uuid4()
    database_id = uuid4()

    dependency = SimpleNamespace(
        source_service_id=payment_id,
        target_service_id=database_id,
    )

    factors = calculate_candidate_factors(
        anomalies=[
            make_anomaly(datetime.now(timezone.utc), "CRITICAL")
        ],
        global_first_seen=datetime.now(timezone.utc),
        global_last_seen=datetime.now(timezone.utc),
        impacted_service_ids={payment_id},
        dependency_edges=[dependency],
        service_id=database_id,
    )

    assert factors["dependency_relevance"] == 1.0


def test_impacted_service_gets_neutral_dependency_relevance():
    payment_id = uuid4()

    factors = calculate_candidate_factors(
        anomalies=[
            make_anomaly(datetime.now(timezone.utc), "HIGH")
        ],
        global_first_seen=datetime.now(timezone.utc),
        global_last_seen=datetime.now(timezone.utc),
        impacted_service_ids={payment_id},
        dependency_edges=[],
        service_id=payment_id,
    )

    assert factors["dependency_relevance"] == 0.5


def test_earlier_anomaly_gets_higher_temporal_score():
    now = datetime.now(timezone.utc)
    earlier = now
    later = now + timedelta(minutes=10)

    factors = calculate_candidate_factors(
        anomalies=[make_anomaly(earlier)],
        global_first_seen=earlier,
        global_last_seen=later,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
    )

    assert factors["temporal_precedence"] == 1.0


def test_critical_severity_scores_higher_than_low():
    now = datetime.now(timezone.utc)

    low_factors = calculate_candidate_factors(
        anomalies=[make_anomaly(now, "LOW")],
        global_first_seen=now,
        global_last_seen=now,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
    )

    critical_factors = calculate_candidate_factors(
        anomalies=[make_anomaly(now, "CRITICAL")],
        global_first_seen=now,
        global_last_seen=now,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
    )

    assert (
        critical_factors["anomaly_severity"]
        > low_factors["anomaly_severity"]
    )


def test_score_is_between_zero_and_one():
    factors = {
        "temporal_precedence": 1.0,
        "dependency_relevance": 1.0,
        "anomaly_severity": 1.0,
        "evidence_coverage": 1.0,
    }

    score = calculate_candidate_score(factors)

    assert score == 1.0


def test_weighted_score_uses_configured_factors():
    factors = {
        "temporal_precedence": 1.0,
        "dependency_relevance": 0.5,
        "anomaly_severity": 0.75,
        "evidence_coverage": 0.3333,
    }

    score = calculate_candidate_score(factors)

    expected = (
        1.0 * 0.25
        + 0.5 * 0.35
        + 0.75 * 0.25
        + 0.3333 * 0.15
    )

    assert score == round(expected, 4)

def test_equal_timestamps_produce_neutral_temporal_score():
    now = datetime.now(timezone.utc)

    factors = calculate_candidate_factors(
        anomalies=[make_anomaly(now)],
        global_first_seen=now,
        global_last_seen=now,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
    )

    assert factors["temporal_precedence"] == 0.5


def test_latest_anomaly_gets_lowest_temporal_score():
    now = datetime.now(timezone.utc)
    latest = now + timedelta(minutes=10)

    factors = calculate_candidate_factors(
        anomalies=[make_anomaly(latest)],
        global_first_seen=now,
        global_last_seen=latest,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
    )

    assert factors["temporal_precedence"] == 0.0


def test_contextual_evidence_gets_half_weight():
    now = datetime.now(timezone.utc)

    direct_id = uuid4()
    context_id = uuid4()

    direct_anomaly = SimpleNamespace(
        id=direct_id,
        detected_at=now,
        severity="HIGH",
    )

    context_anomaly = SimpleNamespace(
        id=context_id,
        detected_at=now,
        severity="HIGH",
    )

    factors = calculate_candidate_factors(
        anomalies=[direct_anomaly, context_anomaly],
        global_first_seen=now,
        global_last_seen=now,
        impacted_service_ids=set(),
        dependency_edges=[],
        service_id=uuid4(),
        direct_anomaly_ids={direct_id},
    )

    # One direct + half of one contextual = 1.5 effective observations.
    assert factors["evidence_coverage"] == 0.5


def test_dependent_caller_gets_lower_relevance_than_called_dependency():
    impacted_id = uuid4()
    caller_id = uuid4()

    dependency = SimpleNamespace(
        source_service_id=caller_id,
        target_service_id=impacted_id,
    )

    factors = calculate_candidate_factors(
        anomalies=[make_anomaly(datetime.now(timezone.utc))],
        global_first_seen=datetime.now(timezone.utc),
        global_last_seen=datetime.now(timezone.utc),
        impacted_service_ids={impacted_id},
        dependency_edges=[dependency],
        service_id=caller_id,
    )

    assert factors["dependency_relevance"] == 0.6