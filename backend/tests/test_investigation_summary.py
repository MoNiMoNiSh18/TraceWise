
from app.services.investigation_summary import (
    _build_recommendations,
    _classify_evidence,
)


def test_classifies_direct_anomaly_evidence():
    assert _classify_evidence("ANOMALY") == "DIRECT"


def test_classifies_contextual_anomaly_evidence():
    assert _classify_evidence("ANOMALY_CONTEXT") == "CONTEXTUAL"


def test_classifies_other_evidence():
    assert _classify_evidence("TRACE") == "OTHER"


def test_recommends_direct_telemetry_for_context_only_candidate():
    hypotheses = [
        {
            "service_id": None,
            "service_name": "demo-database",
            "direct_evidence_count": 0,
        }
    ]

    recommendations = _build_recommendations(
        gaps=[],
        hypotheses=hypotheses,
        temporal_inconclusive=False,
        has_log_or_trace_evidence=True,
    )

    assert any(
        item["title"].startswith("Validate demo-database")
        for item in recommendations
    )


def test_recommends_finer_temporal_investigation():
    recommendations = _build_recommendations(
        gaps=[],
        hypotheses=[],
        temporal_inconclusive=True,
        has_log_or_trace_evidence=True,
    )

    assert any(
        item["title"] == "Improve temporal resolution"
        for item in recommendations
    )


def test_recommends_log_and_trace_correlation():
    recommendations = _build_recommendations(
        gaps=[],
        hypotheses=[],
        temporal_inconclusive=False,
        has_log_or_trace_evidence=False,
    )

    assert any(
        item["title"] == "Correlate logs and distributed traces"
        for item in recommendations
    )


def test_provides_general_validation_when_no_gaps_exist():
    hypotheses = [
        {
            "service_id": None,
            "service_name": "demo-api",
            "direct_evidence_count": 2,
        }
    ]

    recommendations = _build_recommendations(
        gaps=[],
        hypotheses=hypotheses,
        temporal_inconclusive=False,
        has_log_or_trace_evidence=True,
    )

    assert len(recommendations) == 1
    assert recommendations[0]["title"] == "Validate the leading hypothesis"
