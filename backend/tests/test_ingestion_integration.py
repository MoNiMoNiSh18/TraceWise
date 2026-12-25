from datetime import datetime, timedelta, timezone
from uuid import uuid4
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, event, func


from app.models.intelligence import (
    Anomaly,
    Evidence,
    Incident,
    RootCauseCandidate,
    IncidentEvent
)

from app.main import app
from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment, Service
from app.models.telemetry import LogEvent, MetricPoint, TraceSpan
from app.services.api_keys import generate_api_key
import app.services.root_cause_ranking as ranking_service
from app.services.root_cause_ranking import (
    describe_dependency_relationship,
)

@pytest.mark.parametrize(
    "endpoint,record",
    [
        (
            "/api/v1/ingest/logs",
            {
                "level": "INFO",
                "message": "   ",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        ),
        (
            "/api/v1/ingest/metrics",
            {
                "metric_name": "   ",
                "value": 10,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        ),
        (
            "/api/v1/ingest/traces",
            {
                "trace_id": "a" * 32,
                "span_id": "b" * 16,
                "operation_name": "   ",
                "started_at": datetime.now(timezone.utc).isoformat(),
            },
        ),
    ],
)
def test_ingestion_rejects_whitespace_only_fields(
    ingestion_setup,
    endpoint,
    record,
):
    response = ingestion_setup["client"].post(
        endpoint,
        json={
            "service_id": str(ingestion_setup["service"].id),
            "records": [record],
        },
        headers={"X-API-Key": ingestion_setup["raw_key"]},
    )

    assert response.status_code == 422

def test_ingestion_rejects_oversized_metadata(ingestion_setup):
    payload = {
        "service_id": str(ingestion_setup["service"].id),
        "records": [
            {
                "level": "INFO",
                "message": "Metadata size test",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "attributes": {
                    "large_value": "x" * (16 * 1024 + 100),
                },
            }
        ],
    }

    response = ingestion_setup["client"].post(
        "/api/v1/ingest/logs",
        json=payload,
        headers={"X-API-Key": ingestion_setup["raw_key"]},
    )

    assert response.status_code == 422

def test_duplicate_trace_span_rejects_entire_batch(
    ingestion_setup,
):
    client = ingestion_setup["client"]
    db = ingestion_setup["db"]
    service = ingestion_setup["service"]

    headers = {
        "X-API-Key": ingestion_setup["raw_key"],
    }

    now = datetime.now(timezone.utc)

    existing_span = {
        "trace_id": "a" * 32,
        "span_id": "b" * 16,
        "operation_name": "existing-operation",
        "started_at": now.isoformat(),
        "status": "OK",
    }

    initial_response = client.post(
        "/api/v1/ingest/traces",
        json={
            "service_id": str(service.id),
            "records": [existing_span],
        },
        headers=headers,
    )

    assert initial_response.status_code == 200
    assert initial_response.json()["accepted"] == 1

    new_span = {
        "trace_id": "c" * 32,
        "span_id": "d" * 16,
        "operation_name": "new-operation",
        "started_at": now.isoformat(),
        "status": "OK",
    }

    duplicate_response = client.post(
        "/api/v1/ingest/traces",
        json={
            "service_id": str(service.id),
            "records": [
                new_span,
                existing_span,
            ],
        },
        headers=headers,
    )

    assert duplicate_response.status_code == 409

    db.expire_all()

    new_span_count = db.scalar(
        select(func.count(TraceSpan.id)).where(
            TraceSpan.service_id == service.id,
            TraceSpan.trace_id == "c" * 32,
        )
    )

    assert new_span_count == 0

def test_ingestion_accepts_exact_maximum_batch_size(
    ingestion_setup,
):
    now = datetime.now(timezone.utc)

    records = [
        {
            "level": "INFO",
            "message": f"Batch record {index}",
            "timestamp": now.isoformat(),
        }
        for index in range(500)
    ]

    response = ingestion_setup["client"].post(
        "/api/v1/ingest/logs",
        json={
            "service_id": str(ingestion_setup["service"].id),
            "records": records,
        },
        headers={
            "X-API-Key": ingestion_setup["raw_key"],
        },
    )

    assert response.status_code == 200
    assert response.json()["accepted"] == 500

def test_ingestion_rejects_more_than_maximum_batch_size(
    ingestion_setup,
):
    now = datetime.now(timezone.utc).isoformat()

    records = [
        {
            "level": "INFO",
            "message": f"Batch record {index}",
            "timestamp": now,
        }
        for index in range(501)
    ]

    response = ingestion_setup["client"].post(
        "/api/v1/ingest/logs",
        json={
            "service_id": str(ingestion_setup["service"].id),
            "records": records,
        },
        headers={
            "X-API-Key": ingestion_setup["raw_key"],
        },
    )

    assert response.status_code == 422

def test_new_anomaly_attaches_to_existing_incident(ingestion_setup):
    client = ingestion_setup["client"]
    db = ingestion_setup["db"]
    service = ingestion_setup["service"]
    organization = ingestion_setup["organization"]
    raw_key = ingestion_setup["raw_key"]
    headers = {"X-API-Key": raw_key}

    now = datetime.now(timezone.utc)

    initial_anomalies = [
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="LOW",
            score=0.40,
            summary="Latency increased",
            detected_at=now - timedelta(minutes=8),
            details={"metric_name": "latency"},
        ),
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="HIGH",
            score=0.80,
            summary="Error rate increased",
            detected_at=now - timedelta(minutes=5),
            details={"metric_name": "error_rate"},
        ),
    ]

    db.add_all(initial_anomalies)
    db.commit()

    payload = {
        "service_id": str(service.id),
        "lookback_minutes": 30,
        "correlation_window_minutes": 10,
        "min_anomalies": 2,
    }

    first_response = client.post(
        "/api/v1/incidents/correlate",
        json=payload,
        headers=headers,
    )

    assert first_response.status_code == 200
    assert first_response.json()["created"] == 1

    incident_id = UUID(first_response.json()["incidents"][0]["id"])

    # Keep the incident in INVESTIGATING state.
    incident = db.get(Incident, incident_id)
    incident.status = "INVESTIGATING"
    db.commit()

    # This single anomaly should attach to the existing incident.
    new_anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="CRITICAL",
        score=0.95,
        summary="Critical database latency",
        detected_at=now - timedelta(minutes=2),
        details={"metric_name": "database_latency"},
    )

    db.add(new_anomaly)
    db.commit()

    second_response = client.post(
        "/api/v1/incidents/correlate",
        json=payload,
        headers=headers,
    )

    assert second_response.status_code == 200

    result = second_response.json()

    assert result["created"] == 0
    assert result["attached"] == 1
    assert result["skipped_insufficient_anomalies"] == 0
    assert len(result["incidents"]) == 1

    updated_incident = result["incidents"][0]

    assert updated_incident["id"] == str(incident_id)
    assert updated_incident["status"] == "INVESTIGATING"
    assert updated_incident["severity"] == "CRITICAL"
    assert updated_incident["evidence_count"] == 3

    db.expire_all()

    assert db.scalar(
        select(func.count(Evidence.id)).where(
            Evidence.incident_id == incident_id,
            Evidence.source_type == "ANOMALY",
        )
    ) == 3

    assert db.scalar(
    select(func.count(Incident.id)).where(
        Incident.organization_id == organization.id,
        Incident.environment_id == service.environment_id,
    )
) == 1


def test_new_anomaly_does_not_attach_to_resolved_incident(ingestion_setup):
    client = ingestion_setup["client"]
    db = ingestion_setup["db"]
    service = ingestion_setup["service"]
    organization = ingestion_setup["organization"]
    raw_key = ingestion_setup["raw_key"]
    headers = {"X-API-Key": raw_key}

    now = datetime.now(timezone.utc)

    anomalies = [
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="MEDIUM",
            score=0.60,
            summary="Latency increased",
            detected_at=now - timedelta(minutes=8),
            details={"metric_name": "latency"},
        ),
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="HIGH",
            score=0.80,
            summary="Error rate increased",
            detected_at=now - timedelta(minutes=5),
            details={"metric_name": "error_rate"},
        ),
    ]

    db.add_all(anomalies)
    db.commit()

    payload = {
        "service_id": str(service.id),
        "lookback_minutes": 30,
        "correlation_window_minutes": 10,
        "min_anomalies": 2,
    }

    first_response = client.post(
        "/api/v1/incidents/correlate",
        json=payload,
        headers=headers,
    )

    assert first_response.status_code == 200

    incident_id = UUID(first_response.json()["incidents"][0]["id"])

    incident = db.get(Incident, incident_id)
    incident.status = "RESOLVED"
    db.commit()

    new_anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="CRITICAL",
        score=0.95,
        summary="New critical latency anomaly",
        detected_at=now - timedelta(minutes=2),
        details={"metric_name": "latency"},
    )

    db.add(new_anomaly)
    db.commit()

    second_response = client.post(
        "/api/v1/incidents/correlate",
        json=payload,
        headers=headers,
    )

    assert second_response.status_code == 200

    result = second_response.json()

    assert result["created"] == 0
    assert result["attached"] == 0
    assert result["skipped_insufficient_anomalies"] == 1
    assert result["incidents"] == []

    db.expire_all()

    assert db.scalar(
        select(func.count(Evidence.id)).where(
            Evidence.incident_id == incident_id,
            Evidence.source_type == "ANOMALY",
        )
    ) == 2




def test_investigation_api_rejects_invalid_request_payloads(
    ingestion_setup,
    ):
    setup = ingestion_setup
    incident = create_investigation_incident(setup)

    response = setup["client"].post(
        f"/api/v1/incidents/{incident.id}/investigate",
        headers={"X-API-Key": setup["raw_key"]},
        json=[],
    )

    assert response.status_code == 422

def test_investigation_api_returns_404_for_missing_incident(
    ingestion_setup,
):
    setup = ingestion_setup

    response = setup["client"].post(
        f"/api/v1/incidents/{uuid4()}/investigate",
        headers={"X-API-Key": setup["raw_key"]},
        json={},
    )

    assert response.status_code == 404

def test_investigation_api_returns_409_when_incident_is_not_ready(
    ingestion_setup,
):
    setup = ingestion_setup

    incident = create_investigation_incident(
        setup,
        investigated=False,
    )

    response = setup["client"].post(
        f"/api/v1/incidents/{incident.id}/investigate",
        headers={"X-API-Key": setup["raw_key"]},
        json={},
    )

    assert response.status_code == 409

def test_investigation_api_requires_incident_write_scope(
    ingestion_setup,
):
    setup = ingestion_setup
    incident = create_investigation_incident(setup)

    response = setup["client"].post(
        f"/api/v1/incidents/{incident.id}/investigate",
        headers={"X-API-Key": setup["restricted_raw"]},
        json={},
    )

    assert response.status_code == 403



@pytest.fixture
def ingestion_setup():
    """
    Creates isolated organizations, environments, services,
    and API keys in the real PostgreSQL database.

    Test records are removed after the test completes.
    """

    db = SessionLocal()

    suffix = uuid4().hex[:10]

    organization = Organization(
        name=f"Integration Org {suffix}",
        slug=f"integration-org-{suffix}",
    )

    second_organization = Organization(
        name=f"Other Integration Org {suffix}",
        slug=f"other-integration-org-{suffix}",
    )

    db.add_all([organization, second_organization])
    db.flush()

    environment = Environment(
        organization_id=organization.id,
        name="integration",
        slug=f"integration-{suffix}",
        description="Integration testing environment",
    )

    second_environment = Environment(
        organization_id=second_organization.id,
        name="integration",
        slug=f"other-integration-{suffix}",
        description="Second tenant integration environment",
    )

    db.add_all([environment, second_environment])
    db.flush()

    service = Service(
        organization_id=organization.id,
        environment_id=environment.id,
        name="integration-api",
        slug=f"integration-api-{suffix}",
        description="Primary integration test service",
        service_type="application",
    )

    second_service = Service(
        organization_id=second_organization.id,
        environment_id=second_environment.id,
        name="other-integration-api",
        slug=f"other-integration-api-{suffix}",
        description="Service belonging to another tenant",
        service_type="application",
    )

    db.add_all([service, second_service])
    db.flush()

    # Full-access key for the first organization.
    raw_key, prefix, key_hash = generate_api_key()

    full_access_key = APIKey(
        organization_id=organization.id,
        environment_id=environment.id,
        name=f"Integration full access {suffix}",
        key_prefix=prefix,
        key_hash=key_hash,
        scopes=[
                "logs:write",
                "metrics:write",
                "traces:write",
                "logs:read",
                "metrics:read",
                "traces:read",
                "anomalies:read",
                "anomalies:write",
                "incidents:read",
                "incidents:write",
                ],
    )

    # Restricted key: can write logs, but not metrics or traces.
    restricted_raw, restricted_prefix, restricted_hash = (
        generate_api_key()
    )

    restricted_key = APIKey(
        organization_id=organization.id,
        environment_id=environment.id,
        name=f"Integration restricted {suffix}",
        key_prefix=restricted_prefix,
        key_hash=restricted_hash,
        scopes=["logs:write"],
    )

    db.add_all([full_access_key, restricted_key])
    db.commit()
        # Cache identifiers before tests can expire or delete ORM objects.
    organization_id = organization.id
    second_organization_id = second_organization.id
    environment_id = environment.id
    second_environment_id = second_environment.id
    service_id = service.id
    second_service_id = second_service.id
    setup = {
        "client": TestClient(app),
        "db": db,
        "organization": organization,
        "second_organization": second_organization,
        "environment": environment,
        "second_environment": second_environment,
        "service": service,
        "second_service": second_service,
        "raw_key": raw_key,
        "restricted_raw": restricted_raw,
    }

    try:
        yield setup

    finally:
        # Remove telemetry created by this test.
        service_ids = [service_id, second_service_id]
        organization_ids = [
            organization_id,
            second_organization_id,
        ]
          
        db.execute(
              delete(Evidence).where(
                  Evidence.organization_id.in_(organization_ids)
              )
          )
          
        db.execute(
              delete(RootCauseCandidate).where(
                  RootCauseCandidate.organization_id.in_(organization_ids)
              )
          )
        db.execute(
            delete(IncidentEvent).where(
                IncidentEvent.organization_id.in_(organization_ids)
            )
        )

        db.execute(
              delete(Incident).where(
                  Incident.organization_id.in_(organization_ids)
              )
          )
          
        db.execute(
              delete(Anomaly).where(
                  Anomaly.organization_id.in_(organization_ids)
              )
          )     
        
        db.execute(
            delete(LogEvent).where(
                LogEvent.service_id.in_(service_ids)
            )
        )

        db.execute(
            delete(MetricPoint).where(
                MetricPoint.service_id.in_(service_ids)
            )
        )

        db.execute(
            delete(TraceSpan).where(
                TraceSpan.service_id.in_(service_ids)
            )
        )

        # Remove API keys before deleting their organizations.
        db.execute(
            delete(APIKey).where(
                APIKey.organization_id.in_(organization_ids)
            )
        )

        db.execute(
            delete(Service).where(
                Service.id.in_(service_ids)
            )
        )

        db.execute(
            delete(Environment).where(
                Environment.id.in_([
                    environment_id,
                    second_environment_id,
                ])
            )
        )

        db.execute(
            delete(Organization).where(
                Organization.id.in_(organization_ids)
            )
        )

        db.commit()
        db.close()




def test_incident_correlation_and_idempotency(ingestion_setup):
    client = ingestion_setup["client"]
    db = ingestion_setup["db"]
    service = ingestion_setup["service"]
    organization = ingestion_setup["organization"]
    raw_key = ingestion_setup["raw_key"]

    now = datetime.now(timezone.utc)

    anomalies = [
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="LOW",
            score=0.40,
            summary="Latency increased",
            detected_at=now - timedelta(minutes=9),
            details={"metric_name": "latency"},
        ),
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="HIGH",
            score=0.80,
            summary="Error rate increased",
            detected_at=now - timedelta(minutes=6),
            details={"metric_name": "error_rate"},
        ),
        Anomaly(
            organization_id=organization.id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity="MEDIUM",
            score=0.60,
            summary="Throughput decreased",
            detected_at=now - timedelta(minutes=3),
            details={"metric_name": "throughput"},
        ),
    ]

    db.add_all(anomalies)
    db.commit()

    headers = {"X-API-Key": raw_key}

    payload = {
        "service_id": str(service.id),
        "lookback_minutes": 30,
        "correlation_window_minutes": 10,
        "min_anomalies": 2,
    }

    response = client.post(
        "/api/v1/incidents/correlate",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["created"] == 1
    assert result["skipped_insufficient_anomalies"] == 0
    assert result["incidents"][0]["severity"] == "HIGH"
    assert result["incidents"][0]["evidence_count"] == 3

    incident_id = result["incidents"][0]["id"]

    db.expire_all()

    evidence = db.scalars(
        select(Evidence).where(
            Evidence.incident_id == UUID(incident_id)
        )
    ).all()

    assert len(evidence) == 3

    # A repeated request must not create duplicate incidents.
    repeated_response = client.post(
        "/api/v1/incidents/correlate",
        json=payload,
        headers=headers,
    )

    assert repeated_response.status_code == 200

    repeated_result = repeated_response.json()

    assert repeated_result["created"] == 0
    assert repeated_result["skipped_already_correlated"] == 3

    # Verify incident listing and evidence counts.
    list_response = client.get(
        "/api/v1/incidents",
        headers=headers,
    )

    assert list_response.status_code == 200

    listed = list_response.json()

    assert listed["total"] == 1
    assert listed["items"][0]["evidence_count"] == 3


def test_incident_correlation_skips_single_anomaly(ingestion_setup):
    client = ingestion_setup["client"]
    db = ingestion_setup["db"]
    service = ingestion_setup["service"]
    organization = ingestion_setup["organization"]
    raw_key = ingestion_setup["raw_key"]

    anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="MEDIUM",
        score=0.60,
        summary="Single unusual metric",
        detected_at=datetime.now(timezone.utc),
        details={"metric_name": "latency"},
    )

    db.add(anomaly)
    db.commit()

    response = client.post(
        "/api/v1/incidents/correlate",
        json={
            "service_id": str(service.id),
            "lookback_minutes": 30,
            "correlation_window_minutes": 10,
            "min_anomalies": 2,
        },
        headers={"X-API-Key": raw_key},
    )

    assert response.status_code == 200

    result = response.json()

    assert result["created"] == 0
    assert result["skipped_insufficient_anomalies"] == 1
    assert result["incidents"] == []


def test_incident_endpoints_enforce_scope_and_tenant_access(
    ingestion_setup,
):
    client = ingestion_setup["client"]
    service = ingestion_setup["service"]
    second_service = ingestion_setup["second_service"]

    restricted_headers = {
        "X-API-Key": ingestion_setup["restricted_raw"]
    }

    # The restricted key does not have incidents:write.
    write_response = client.post(
        "/api/v1/incidents/correlate",
        json={
            "service_id": str(service.id),
            "lookback_minutes": 30,
            "correlation_window_minutes": 10,
            "min_anomalies": 2,
        },
        headers=restricted_headers,
    )

    assert write_response.status_code == 403

    # The restricted key does not have incidents:read either.
    read_response = client.get(
        "/api/v1/incidents",
        headers=restricted_headers,
    )

    assert read_response.status_code == 403

    # A fully authorized key still cannot access another tenant's service.
    cross_tenant_response = client.post(
        "/api/v1/incidents/correlate",
        json={
            "service_id": str(second_service.id),
            "lookback_minutes": 30,
            "correlation_window_minutes": 10,
            "min_anomalies": 2,
        },
        headers={
            "X-API-Key": ingestion_setup["raw_key"]
        },
    )

    assert cross_tenant_response.status_code == 404

def test_complete_telemetry_ingestion_and_security(
    ingestion_setup,
):
    client = ingestion_setup["client"]
    db = ingestion_setup["db"]

    service_id = str(ingestion_setup["service"].id)
    second_service_id = str(
        ingestion_setup["second_service"].id
    )

    raw_key = ingestion_setup["raw_key"]
    restricted_raw = ingestion_setup["restricted_raw"]

    headers = {"X-API-Key": raw_key}

    now = datetime.now(timezone.utc)

    # -------------------------------------------------
    # 1. LOG INGESTION
    # -------------------------------------------------

    log_payload = {
        "service_id": service_id,
        "records": [
            {
                "level": "ERROR",
                "message": "Payment service connection failed",
                "timestamp": now.isoformat(),
                "attributes": {
                    "component": "payment",
                    "http_status": 503,
                    "source": "integration-test",
                },
            }
        ],
    }

    log_response = client.post(
        "/api/v1/ingest/logs",
        json=log_payload,
        headers=headers,
    )

    assert log_response.status_code == 200
    assert log_response.json()["accepted"] == 1

    # -------------------------------------------------
    # 2. METRIC INGESTION
    # -------------------------------------------------

    metric_payload = {
        "service_id": service_id,
        "records": [
            {
                "metric_name": "http_request_duration_ms",
                "value": 850.5,
                "unit": "ms",
                "timestamp": now.isoformat(),
                "labels": {
                    "endpoint": "/api/payments",
                    "method": "POST",
                },
            }
        ],
    }

    metric_response = client.post(
        "/api/v1/ingest/metrics",
        json=metric_payload,
        headers=headers,
    )

    assert metric_response.status_code == 200
    assert metric_response.json()["accepted"] == 1

    # -------------------------------------------------
    # 3. TRACE INGESTION
    # -------------------------------------------------

    trace_payload = {
        "service_id": service_id,
        "records": [
            {
                "trace_id": "a" * 32,
                "span_id": "b" * 16,
                "parent_span_id": None,
                "operation_name": "POST /api/payments",
                "started_at": now.isoformat(),
                "ended_at": (
                    now + timedelta(milliseconds=850)
                ).isoformat(),
                "status": "ERROR",
                "attributes": {
                    "component": "payment",
                    "error": "connection_timeout",
                },
            }
        ],
    }

    trace_response = client.post(
        "/api/v1/ingest/traces",
        json=trace_payload,
        headers=headers,
    )

    assert trace_response.status_code == 200
    assert trace_response.json()["accepted"] == 1

    # -------------------------------------------------
    # 4. INVALID API KEY
    # -------------------------------------------------

    invalid_response = client.post(
        "/api/v1/ingest/logs",
        json=log_payload,
        headers={"X-API-Key": "tw_live_invalid_key"},
    )

    assert invalid_response.status_code == 401

    # -------------------------------------------------
    # 5. INSUFFICIENT SCOPE
    # -------------------------------------------------

    restricted_response = client.post(
        "/api/v1/ingest/metrics",
        json=metric_payload,
        headers={"X-API-Key": restricted_raw},
    )

    assert restricted_response.status_code == 403

    # -------------------------------------------------
    # 6. CROSS-TENANT SERVICE ACCESS
    # -------------------------------------------------

    cross_tenant_payload = {
        "service_id": second_service_id,
        "records": log_payload["records"],
    }

    cross_tenant_response = client.post(
        "/api/v1/ingest/logs",
        json=cross_tenant_payload,
        headers=headers,
    )

    assert cross_tenant_response.status_code == 404

    # -------------------------------------------------
    # 7. VERIFY ACTUAL POSTGRESQL RECORDS
    # -------------------------------------------------

    db.expire_all()

    stored_log = db.scalar(
        select(LogEvent).where(
            LogEvent.service_id
            == ingestion_setup["service"].id,
            LogEvent.message
            == "Payment service connection failed",
        )
    )

    stored_metric = db.scalar(
        select(MetricPoint).where(
            MetricPoint.service_id
            == ingestion_setup["service"].id,
            MetricPoint.metric_name
            == "http_request_duration_ms",
        )
    )

    stored_trace = db.scalar(
        select(TraceSpan).where(
            TraceSpan.service_id
            == ingestion_setup["service"].id,
            TraceSpan.trace_id == "a" * 32,
        )
    )

    assert stored_log is not None
    assert stored_log.level == "ERROR"
    assert stored_log.organization_id == (
        ingestion_setup["organization"].id
    )

    assert stored_metric is not None
    assert stored_metric.value == 850.5
    assert stored_metric.unit == "ms"

    assert stored_trace is not None
    assert stored_trace.status == "ERROR"
    assert stored_trace.operation_name == "POST /api/payments"


    # -------------------------------------------------
    # 8. QUERY LOGS
    # -------------------------------------------------

    logs_query = client.get(
        "/api/v1/telemetry/logs",
        params={
            "service_id": service_id,
            "level": "ERROR",
            "limit": 10,
            "offset": 0,
        },
        headers=headers,
    )

    assert logs_query.status_code == 200

    logs_data = logs_query.json()

    assert logs_data["total"] == 1
    assert len(logs_data["items"]) == 1
    assert (
        logs_data["items"][0]["message"]
        == "Payment service connection failed"
    )

    # Pagination: the second page should be empty.
    second_page = client.get(
        "/api/v1/telemetry/logs",
        params={
            "service_id": service_id,
            "limit": 1,
            "offset": 1,
        },
        headers=headers,
    )

    assert second_page.status_code == 200
    assert second_page.json()["total"] == 1
    assert second_page.json()["items"] == []

    # -------------------------------------------------
    # 9. QUERY METRICS
    # -------------------------------------------------

    metrics_query = client.get(
        "/api/v1/telemetry/metrics",
        params={
            "service_id": service_id,
            "metric_name": "http_request_duration_ms",
        },
        headers=headers,
    )

    assert metrics_query.status_code == 200

    metrics_data = metrics_query.json()

    assert metrics_data["total"] == 1
    assert metrics_data["items"][0]["value"] == 850.5

    # -------------------------------------------------
    # 10. QUERY TRACES
    # -------------------------------------------------

    traces_query = client.get(
        "/api/v1/telemetry/traces",
        params={
            "service_id": service_id,
            "trace_id": "a" * 32,
            "status": "ERROR",
        },
        headers=headers,
    )

    assert traces_query.status_code == 200

    traces_data = traces_query.json()

    assert traces_data["total"] == 1
    assert traces_data["items"][0]["status"] == "ERROR"

    # -------------------------------------------------
    # 11. READ PERMISSION CHECK
    # -------------------------------------------------

    restricted_read = client.get(
        "/api/v1/telemetry/logs",
        params={"service_id": service_id},
        headers={"X-API-Key": restricted_raw},
    )

    assert restricted_read.status_code == 403

    # -------------------------------------------------
    # 12. CROSS-TENANT QUERY CHECK
    # -------------------------------------------------

    cross_tenant_query = client.get(
        "/api/v1/telemetry/logs",
        params={"service_id": second_service_id},
        headers=headers,
    )

    assert cross_tenant_query.status_code == 404

    # -------------------------------------------------
    # 13. INVALID TIME RANGE
    # -------------------------------------------------

    invalid_time_range = client.get(
        "/api/v1/telemetry/logs",
        params={
            "service_id": service_id,
            "start_time": (
                now.isoformat()
            ),
            "end_time": (
                (now - timedelta(minutes=1)).isoformat()
            ),
        },
        headers=headers,
    )

    assert invalid_time_range.status_code == 422


def create_investigation_incident(setup, investigated=True, other_tenant=False):
    """Create an incident, optionally with an existing ranked candidate."""

    db = setup["db"]

    organization = (
        setup["second_organization"]
        if other_tenant
        else setup["organization"]
    )
    environment = (
        setup["second_environment"]
        if other_tenant
        else setup["environment"]
    )
    service = (
        setup["second_service"]
        if other_tenant
        else setup["service"]
    )

    now = datetime.now(timezone.utc)

    incident = Incident(
        organization_id=organization.id,
        environment_id=environment.id,
        title="Integration investigation incident",
        description="Created for Batch 10 API regression tests",
        severity="HIGH",
        status="OPEN",
        started_at=now,
    )
    db.add(incident)
    db.flush()

    if investigated:
        evidence = Evidence(
            organization_id=organization.id,
            incident_id=incident.id,
            source_type="ANOMALY_CONTEXT",
            source_id=None,
            summary="Contextual integration-test observation",
            observed_at=now,
            payload={"severity": "HIGH"},
        )
        db.add(evidence)
        db.flush()

        candidate = RootCauseCandidate(
            organization_id=organization.id,
            incident_id=incident.id,
            service_id=service.id,
            title=f"Potential root cause: {service.name}",
            explanation="Integration-test hypothesis.",
            confidence_score=0.75,
            rank=1,
            evidence_ids=[str(evidence.id)],
        )
        db.add(candidate)

    db.commit()
    return incident


def test_investigation_read_endpoints_return_success(ingestion_setup):
    setup = ingestion_setup
    incident = create_investigation_incident(setup)

    headers = {"X-API-Key": setup["raw_key"]}
    client = setup["client"]

    endpoints = [
        f"/api/v1/incidents/{incident.id}/summary",
        f"/api/v1/incidents/{incident.id}/timeline",
        f"/api/v1/incidents/{incident.id}/root-causes",
    ]

    for endpoint in endpoints:
        response = client.get(endpoint, headers=headers)
        assert response.status_code == 200, (
            f"{endpoint} returned {response.status_code}: "
            f"{response.text}"
        )


def test_investigation_summary_rejects_uninvestigated_incident(
    ingestion_setup,
):
    setup = ingestion_setup
    incident = create_investigation_incident(
        setup,
        investigated=False,
    )

    response = setup["client"].get(
        f"/api/v1/incidents/{incident.id}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 409
    assert "not been investigated" in response.json()["detail"]


def test_investigation_read_endpoints_require_api_key(ingestion_setup):
    setup = ingestion_setup
    incident = create_investigation_incident(setup)

    endpoints = [
        f"/api/v1/incidents/{incident.id}/summary",
        f"/api/v1/incidents/{incident.id}/timeline",
        f"/api/v1/incidents/{incident.id}/root-causes",
    ]

    for endpoint in endpoints:
        response = setup["client"].get(endpoint)
        assert response.status_code == 401


def test_investigation_read_endpoints_enforce_scope(ingestion_setup):
    setup = ingestion_setup
    incident = create_investigation_incident(setup)

    headers = {"X-API-Key": setup["restricted_raw"]}

    endpoints = [
        f"/api/v1/incidents/{incident.id}/summary",
        f"/api/v1/incidents/{incident.id}/timeline",
        f"/api/v1/incidents/{incident.id}/root-causes",
    ]

    for endpoint in endpoints:
        response = setup["client"].get(endpoint, headers=headers)
        assert response.status_code == 403


def test_investigation_endpoints_prevent_cross_tenant_access(
    ingestion_setup,
):
    setup = ingestion_setup

    foreign_incident = create_investigation_incident(
        setup,
        other_tenant=True,
    )

    headers = {"X-API-Key": setup["raw_key"]}

    endpoints = [
        f"/api/v1/incidents/{foreign_incident.id}/summary",
        f"/api/v1/incidents/{foreign_incident.id}/timeline",
        f"/api/v1/incidents/{foreign_incident.id}/root-causes",
    ]

    for endpoint in endpoints:
        response = setup["client"].get(endpoint, headers=headers)
        assert response.status_code == 404



def test_revoked_api_key_cannot_access_investigation(ingestion_setup):
    setup = ingestion_setup
    db = setup["db"]

    api_key = db.scalar(
        select(APIKey).where(
            APIKey.key_prefix == setup["raw_key"][:16]
        )
    )
    assert api_key is not None

    api_key.revoked_at = datetime.now(timezone.utc)
    db.commit()

    response = setup["client"].get(
        f"/api/v1/incidents/{uuid4()}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 401
    assert "revoked" in response.json()["detail"].lower()


def test_expired_api_key_cannot_access_investigation(ingestion_setup):
    setup = ingestion_setup
    db = setup["db"]

    api_key = db.scalar(
        select(APIKey).where(
            APIKey.key_prefix == setup["raw_key"][:16]
        )
    )
    assert api_key is not None

    api_key.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()

    response = setup["client"].get(
        f"/api/v1/incidents/{uuid4()}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_inactive_organization_cannot_access_investigation(
    ingestion_setup,
):
    setup = ingestion_setup
    db = setup["db"]

    setup["organization"].is_active = False
    db.commit()

    response = setup["client"].get(
        f"/api/v1/incidents/{uuid4()}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 403
    assert "inactive" in response.json()["detail"].lower()



def test_environment_scoped_key_cannot_access_another_environment(
    ingestion_setup,
):
    setup = ingestion_setup
    db = setup["db"]

    suffix = uuid4().hex[:10]
    now = datetime.now(timezone.utc)

    # Same organization, but a different environment.
    other_environment = Environment(
        organization_id=setup["organization"].id,
        name=f"staging-{suffix}",
        slug=f"staging-{suffix}",
        description="Second environment for isolation testing",
    )
    db.add(other_environment)
    db.flush()

    other_service = Service(
        organization_id=setup["organization"].id,
        environment_id=other_environment.id,
        name=f"staging-api-{suffix}",
        slug=f"staging-api-{suffix}",
        description="Service in the second environment",
        service_type="application",
    )
    db.add(other_service)
    db.flush()
    other_service_id = other_service.id
    other_environment_id = other_environment.id

    incident = Incident(
        organization_id=setup["organization"].id,
        environment_id=other_environment.id,
        title="Staging environment incident",
        description="Environment isolation regression test",
        severity="HIGH",
        status="OPEN",
        started_at=now,
    )
    db.add(incident)
    db.flush()
    incident_id = incident.id

    evidence = Evidence(
        organization_id=setup["organization"].id,
        incident_id=incident.id,
        source_type="ANOMALY_CONTEXT",
        source_id=None,
        summary="Staging contextual observation",
        observed_at=now,
        payload={"severity": "HIGH"},
    )
    db.add(evidence)
    db.flush()

    candidate = RootCauseCandidate(
        organization_id=setup["organization"].id,
        incident_id=incident.id,
        service_id=other_service.id,
        title=f"Potential root cause: {other_service.name}",
        explanation="Staging environment test hypothesis.",
        confidence_score=0.75,
        rank=1,
        evidence_ids=[str(evidence.id)],
    )
    db.add(candidate)
    db.commit()

    try:
        response = setup["client"].get(
            f"/api/v1/incidents/{incident.id}/summary",
            headers={"X-API-Key": setup["raw_key"]},
        )

        assert response.status_code == 404

    
    finally:
        # Recover the session if the request or assertion caused
        # a database transaction failure.
        db.rollback()

        # Delete dependent records first, using bulk deletes.
        # This avoids ORM relationship cascades deleting the same
        # objects more than once.
        db.query(RootCauseCandidate).filter(
            RootCauseCandidate.incident_id == incident_id
        ).delete(synchronize_session=False)

        db.query(Evidence).filter(
            Evidence.incident_id == incident_id
        ).delete(synchronize_session=False)

        db.query(Incident).filter(
            Incident.id == incident_id
        ).delete(synchronize_session=False)

        db.query(Service).filter(
            Service.id == other_service_id
        ).delete(synchronize_session=False)

        db.query(Environment).filter(
            Environment.id == other_environment_id
        ).delete(synchronize_session=False)

        db.commit()


def test_foreign_tenant_cannot_access_investigation_resources(
    ingestion_setup,
):
    setup = ingestion_setup
    foreign_incident = create_investigation_incident(
        setup,
        other_tenant=True,
    )

    headers = {"X-API-Key": setup["raw_key"]}

    endpoints = [
        f"/api/v1/incidents/{foreign_incident.id}/summary",
        f"/api/v1/incidents/{foreign_incident.id}/timeline",
        f"/api/v1/incidents/{foreign_incident.id}/root-causes",
    ]

    for endpoint in endpoints:
        response = setup["client"].get(endpoint, headers=headers)
        assert response.status_code == 404, (
            f"{endpoint}: {response.status_code} - {response.text}"
        )


def test_investigation_endpoints_return_404_for_unknown_incident(
    ingestion_setup,
):
    setup = ingestion_setup

    unknown_id = uuid4()
    headers = {"X-API-Key": setup["raw_key"]}

    endpoints = [
        f"/api/v1/incidents/{unknown_id}/summary",
        f"/api/v1/incidents/{unknown_id}/timeline",
        f"/api/v1/incidents/{unknown_id}/root-causes",
    ]

    for endpoint in endpoints:
        response = setup["client"].get(endpoint, headers=headers)
        assert response.status_code == 404


def test_investigation_endpoints_reject_malformed_incident_uuid(
    ingestion_setup,
):
    setup = ingestion_setup
    headers = {"X-API-Key": setup["raw_key"]}

    endpoints = [
        "/api/v1/incidents/not-a-uuid/summary",
        "/api/v1/incidents/not-a-uuid/timeline",
        "/api/v1/incidents/not-a-uuid/root-causes",
    ]

    for endpoint in endpoints:
        response = setup["client"].get(endpoint, headers=headers)
        assert response.status_code == 422



def test_summary_handles_malformed_candidate_evidence_ids(
    ingestion_setup,
):
    setup = ingestion_setup
    db = setup["db"]

    incident = create_investigation_incident(setup)

    candidate = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident.id)
        .first()
    )

    assert candidate is not None

    candidate.evidence_ids = [
        "not-a-valid-uuid",
        None,
        "another-invalid-reference",
    ]
    db.commit()

    response = setup["client"].get(
        f"/api/v1/incidents/{incident.id}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 200, response.text

    body = response.json()
    assert body["ranked_hypotheses"]

    for hypothesis in body["ranked_hypotheses"]:
        assert hypothesis["supporting_evidence"] == []

def test_summary_does_not_include_evidence_from_another_incident(ingestion_setup):
    setup = ingestion_setup
    db = setup["db"]

    incident = create_investigation_incident(setup)
    other_incident = create_investigation_incident(setup)

    candidate = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident.id)
        .first()
    )

    foreign_evidence = (
        db.query(Evidence)
        .filter(Evidence.incident_id == other_incident.id)
        .first()
    )

    assert candidate is not None
    assert foreign_evidence is not None

    foreign_evidence_id = str(foreign_evidence.id)

    candidate.evidence_ids = list(candidate.evidence_ids or []) + [
        foreign_evidence_id
    ]
    db.commit()

    response = setup["client"].get(
        f"/api/v1/incidents/{incident.id}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 200, response.text

    # Evidence belonging to another incident must never appear.
    assert foreign_evidence_id not in response.text

def test_summary_ignores_nonexistent_candidate_evidence_ids(ingestion_setup):
    setup = ingestion_setup
    db = setup["db"]

    incident = create_investigation_incident(setup)

    candidate = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident.id)
        .first()
    )

    assert candidate is not None

    nonexistent_evidence_id = str(uuid4())

    candidate.evidence_ids = list(candidate.evidence_ids or []) + [
        nonexistent_evidence_id
    ]
    db.commit()

    response = setup["client"].get(
        f"/api/v1/incidents/{incident.id}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 200, response.text
    assert nonexistent_evidence_id not in response.text


def test_summary_evidence_counts_match_supporting_evidence(
    ingestion_setup,
):
    setup = ingestion_setup
    db = setup["db"]

    incident = create_investigation_incident(setup)

    candidate = (
        db.query(RootCauseCandidate)
        .filter(
            RootCauseCandidate.incident_id == incident.id
        )
        .first()
    )

    assert candidate is not None

    response = setup["client"].get(
        f"/api/v1/incidents/{incident.id}/summary",
        headers={"X-API-Key": setup["raw_key"]},
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["ranking_method"] == "deterministic_weighted_heuristic_v2"

    hypotheses = body["ranked_hypotheses"]

    assert hypotheses

    hypothesis = next(
        item
        for item in hypotheses
        if item["candidate_id"] == str(candidate.id)
    )

    supporting = hypothesis["supporting_evidence"]

    direct_count = sum(
        item["classification"] == "DIRECT"
        for item in supporting
    )

    contextual_count = sum(
        item["classification"] == "CONTEXTUAL"
        for item in supporting
    )

    assert hypothesis["evidence_count"] == len(supporting)
    assert hypothesis["direct_evidence_count"] == direct_count
    assert hypothesis["contextual_evidence_count"] == contextual_count

    assert hypothesis["rank"] == candidate.rank
    assert hypothesis["heuristic_score"] == candidate.confidence_score

def test_investigation_rolls_back_context_evidence_on_failure(
    ingestion_setup,
    monkeypatch,
):
    setup = ingestion_setup
    db = setup["db"]
    organization = setup["organization"]
    service = setup["service"]

    now = datetime.now(timezone.utc)

    incident = Incident(
        organization_id=organization.id,
        environment_id=service.environment_id,
        title="Rollback integration incident",
        severity="HIGH",
        status="OPEN",
        started_at=now,
    )

    db.add(incident)
    db.flush()

    original_anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="HIGH",
        score=0.9,
        summary="Original incident anomaly",
        detected_at=now,
        details={},
    )

    contextual_anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="MEDIUM",
        score=0.6,
        summary="Contextual anomaly",
        detected_at=now + timedelta(minutes=2),
        details={},
    )

    db.add_all([original_anomaly, contextual_anomaly])
    db.flush()

    original_evidence = Evidence(
        organization_id=organization.id,
        incident_id=incident.id,
        source_type="ANOMALY",
        source_id=original_anomaly.id,
        summary=original_anomaly.summary,
        observed_at=now,
        payload={},
    )

    db.add(original_evidence)
    db.commit()

    api_key = db.scalar(
        select(APIKey).where(
            APIKey.organization_id == organization.id,
            APIKey.key_prefix == setup["raw_key"][:16],
        )
    )

    assert api_key is not None

    def simulate_ranking_failure(*args, **kwargs):
        raise RuntimeError("Simulated ranking failure")

    monkeypatch.setattr(
        ranking_service,
        "calculate_candidate_factors",
        simulate_ranking_failure,
    )

    with pytest.raises(RuntimeError, match="Simulated ranking failure"):
        ranking_service.investigate_incident(
            db=db,
            api_key=api_key,
            incident_id=incident.id,
        )

    db.expire_all()

    evidence = db.scalars(
        select(Evidence).where(
            Evidence.incident_id == incident.id
        )
    ).all()

    # The original evidence remains; newly created context evidence
    # must have been rolled back.
    assert len(evidence) == 1
    assert evidence[0].source_type == "ANOMALY"

def test_repeated_investigation_reuses_context_evidence(ingestion_setup):
    setup = ingestion_setup
    db = setup["db"]
    organization = setup["organization"]
    service = setup["service"]
    now = datetime.now(timezone.utc)

    incident = Incident(
        organization_id=organization.id,
        environment_id=service.environment_id,
        title="Repeated investigation test",
        severity="HIGH",
        status="OPEN",
        started_at=now,
    )
    db.add(incident)
    db.flush()

    original_anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="HIGH",
        score=0.9,
        summary="Original anomaly",
        detected_at=now,
        details={},
    )

    contextual_anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="MEDIUM",
        score=0.6,
        summary="Nearby contextual anomaly",
        detected_at=now + timedelta(minutes=2),
        details={},
    )

    db.add_all([original_anomaly, contextual_anomaly])
    db.flush()

    db.add(
        Evidence(
            organization_id=organization.id,
            incident_id=incident.id,
            source_type="ANOMALY",
            source_id=original_anomaly.id,
            summary=original_anomaly.summary,
            observed_at=now,
            payload={},
        )
    )
    db.commit()

    api_key = db.scalar(
        select(APIKey).where(
            APIKey.organization_id == organization.id,
            APIKey.key_prefix == setup["raw_key"][:16],
        )
    )
    assert api_key is not None

    first_result = ranking_service.investigate_incident(
        db=db,
        api_key=api_key,
        incident_id=incident.id,
    )

    first_candidates = [
        (
            candidate.service_id,
            candidate.rank,
            candidate.confidence_score,
            tuple(candidate.evidence_ids or []),
        )
        for candidate in first_result["candidates"]
    ]

    second_result = ranking_service.investigate_incident(
        db=db,
        api_key=api_key,
        incident_id=incident.id,
    )

    second_candidates = [
        (
            candidate.service_id,
            candidate.rank,
            candidate.confidence_score,
            tuple(candidate.evidence_ids or []),
        )
        for candidate in second_result["candidates"]
    ]

    context_evidence = db.scalars(
        select(Evidence).where(
            Evidence.incident_id == incident.id,
            Evidence.source_type == "ANOMALY_CONTEXT",
            Evidence.source_id == contextual_anomaly.id,
        )
    ).all()

    assert len(context_evidence) == 1
    assert first_result["candidate_count"] == second_result["candidate_count"]
    assert first_candidates == second_candidates

    @pytest.mark.parametrize(
    ("pre_window_minutes", "post_window_minutes"),
    [
        (-1, 30),
        (10, -1),
        (-1, -1),
    ],
)

    def test_investigation_rejects_negative_time_windows(
        ingestion_setup,
        pre_window_minutes,
        post_window_minutes,
    ):
        setup = ingestion_setup
        db = setup["db"]
        organization = setup["organization"]

        api_key = db.scalar(
            select(APIKey).where(
                APIKey.organization_id == organization.id,
                APIKey.key_prefix == setup["raw_key"][:16],
            )
        )
        assert api_key is not None

        with pytest.raises(ValueError):
            ranking_service.investigate_incident(
                db=db,
                api_key=api_key,
                incident_id=uuid4(),
                pre_window_minutes=pre_window_minutes,
                post_window_minutes=post_window_minutes,
            )

def test_failed_candidate_replacement_preserves_previous_candidates(
    ingestion_setup,
):
    setup = ingestion_setup
    db = setup["db"]
    organization = setup["organization"]
    service = setup["service"]
    now = datetime.now(timezone.utc)

    incident = Incident(
        organization_id=organization.id,
        environment_id=service.environment_id,
        title="Candidate replacement rollback test",
        severity="HIGH",
        status="OPEN",
        started_at=now,
    )
    db.add(incident)
    db.flush()

    anomaly = Anomaly(
        organization_id=organization.id,
        environment_id=service.environment_id,
        service_id=service.id,
        anomaly_type="METRIC_DEVIATION",
        severity="HIGH",
        score=0.9,
        summary="Candidate replacement anomaly",
        detected_at=now,
        details={},
    )
    db.add(anomaly)
    db.flush()

    evidence = Evidence(
        organization_id=organization.id,
        incident_id=incident.id,
        source_type="ANOMALY",
        source_id=anomaly.id,
        summary=anomaly.summary,
        observed_at=now,
        payload={},
    )
    db.add(evidence)
    db.flush()

    previous_candidate = RootCauseCandidate(
        organization_id=organization.id,
        incident_id=incident.id,
        service_id=service.id,
        title="Previous valid candidate",
        explanation="Existing candidate before replacement.",
        confidence_score=0.5,
        rank=1,
        evidence_ids=[],
    )
    db.add(previous_candidate)
    db.commit()

    previous_candidate_id = previous_candidate.id

    api_key = db.scalar(
        select(APIKey).where(
            APIKey.organization_id == organization.id,
            APIKey.key_prefix == setup["raw_key"][:16],
        )
    )
    assert api_key is not None

    def fail_candidate_insert(session, flush_context, instances):
        if any(
            isinstance(item, RootCauseCandidate)
            for item in session.new
        ):
            raise RuntimeError("Simulated candidate insertion failure")

    event.listen(db, "before_flush", fail_candidate_insert)

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated candidate insertion failure",
        ):
            ranking_service.investigate_incident(
                db=db,
                api_key=api_key,
                incident_id=incident.id,
            )
    finally:
        event.remove(db, "before_flush", fail_candidate_insert)

    db.expire_all()

    remaining_candidates = db.scalars(
        select(RootCauseCandidate).where(
            RootCauseCandidate.incident_id == incident.id,
            RootCauseCandidate.organization_id == organization.id,
        )
    ).all()

    assert len(remaining_candidates) == 1
    assert remaining_candidates[0].id == previous_candidate_id
    assert remaining_candidates[0].title == "Previous valid candidate"        