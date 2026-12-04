from datetime import datetime, timedelta, timezone
from uuid import uuid4
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.models.intelligence import (
    Anomaly,
    Evidence,
    Incident,
    RootCauseCandidate,
)
from app.main import app
from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment, Service
from app.models.telemetry import LogEvent, MetricPoint, TraceSpan
from app.services.api_keys import generate_api_key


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
        service_ids = [service.id, second_service.id]
        organization_ids = [organization.id,second_organization.id,]
          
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
                APIKey.organization_id.in_([
                    organization.id,
                    second_organization.id,
                ])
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
                    environment.id,
                    second_environment.id,
                ])
            )
        )

        db.execute(
            delete(Organization).where(
                Organization.id.in_([
                    organization.id,
                    second_organization.id,
                ])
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
