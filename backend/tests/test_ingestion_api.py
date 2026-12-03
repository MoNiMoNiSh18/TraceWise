from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_ingestion_routes_are_registered():
    paths = app.openapi()["paths"]

    assert "/api/v1/ingest/logs" in paths
    assert "/api/v1/ingest/metrics" in paths
    assert "/api/v1/ingest/traces" in paths


def test_logs_endpoint_requires_api_key():
    response = client.post(
        "/api/v1/ingest/logs",
        json={
            "service_id": "00000000-0000-0000-0000-000000000001",
            "records": [
                {
                    "level": "ERROR",
                    "message": "Test error",
                    "timestamp": "2026-11-24T01:30:00Z",
                }
            ],
        },
    )

    assert response.status_code == 401
