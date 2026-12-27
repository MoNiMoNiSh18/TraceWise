from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment, Service
from app.services.api_keys import generate_api_key


@pytest.fixture
def service_setup():
    db = SessionLocal()
    suffix = uuid4().hex[:10]

    organization = Organization(
        name=f"Services Org {suffix}",
        slug=f"services-org-{suffix}",
    )

    other_organization = Organization(
        name=f"Other Services Org {suffix}",
        slug=f"other-services-org-{suffix}",
    )

    db.add_all([organization, other_organization])
    db.flush()

    development = Environment(
        organization_id=organization.id,
        name="development",
        slug=f"development-{suffix}",
    )

    production = Environment(
        organization_id=organization.id,
        name="production",
        slug=f"production-{suffix}",
    )

    other_environment = Environment(
        organization_id=other_organization.id,
        name="development",
        slug=f"other-development-{suffix}",
    )

    db.add_all([
        development,
        production,
        other_environment,
    ])
    db.flush()

    services = [
        Service(
            organization_id=organization.id,
            environment_id=development.id,
            name="payment-api",
            slug=f"payment-api-{suffix}",
            description="Payment API service",
            service_type="api",
        ),
        Service(
            organization_id=organization.id,
            environment_id=development.id,
            name="database",
            slug=f"database-{suffix}",
            description="Development database",
            service_type="database",
        ),
        Service(
            organization_id=organization.id,
            environment_id=production.id,
            name="production-api",
            slug=f"production-api-{suffix}",
            description="Production API service",
            service_type="api",
        ),
        Service(
            organization_id=other_organization.id,
            environment_id=other_environment.id,
            name="other-api",
            slug=f"other-api-{suffix}",
            description="Another organization's API",
            service_type="api",
        ),
    ]

    db.add_all(services)
    db.flush()

    env_raw, env_prefix, env_hash = generate_api_key()
    org_raw, org_prefix, org_hash = generate_api_key()
    restricted_raw, restricted_prefix, restricted_hash = generate_api_key()

    env_key = APIKey(
        organization_id=organization.id,
        environment_id=development.id,
        name=f"Development services key {suffix}",
        key_prefix=env_prefix,
        key_hash=env_hash,
        scopes=["services:read"],
    )

    org_key = APIKey(
        organization_id=organization.id,
        environment_id=None,
        name=f"Organization services key {suffix}",
        key_prefix=org_prefix,
        key_hash=org_hash,
        scopes=["services:read"],
    )

    restricted_key = APIKey(
        organization_id=organization.id,
        environment_id=development.id,
        name=f"Restricted services key {suffix}",
        key_prefix=restricted_prefix,
        key_hash=restricted_hash,
        scopes=["logs:write"],
    )

    db.add_all([
        env_key,
        org_key,
        restricted_key,
    ])
    db.commit()

    setup = {
        "client": TestClient(app),
        "db": db,
        "organization": organization,
        "other_organization": other_organization,
        "development": development,
        "production": production,
        "other_environment": other_environment,
        "services": services,
        "env_raw": env_raw,
        "org_raw": org_raw,
        "restricted_raw": restricted_raw,
    }

    try:
        yield setup

    finally:
        organization_ids = [
            organization.id,
            other_organization.id,
        ]

        db.execute(
            delete(APIKey).where(
                APIKey.organization_id.in_(organization_ids)
            )
        )

        db.execute(
            delete(Service).where(
                Service.organization_id.in_(organization_ids)
            )
        )

        db.execute(
            delete(Environment).where(
                Environment.organization_id.in_(organization_ids)
            )
        )

        db.execute(
            delete(Organization).where(
                Organization.id.in_(organization_ids)
            )
        )

        db.commit()
        db.close()


def test_services_route_is_registered():
    paths = app.openapi()["paths"]

    assert "/api/v1/services" in paths


def test_list_services_with_environment_scoped_key(service_setup):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        headers={
            "X-API-Key": service_setup["env_raw"],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 2
    assert len(result["items"]) == 2

    returned_environment_ids = {
        item["environment_id"]
        for item in result["items"]
    }

    assert returned_environment_ids == {
        str(service_setup["development"].id)
    }


def test_environment_scoped_key_cannot_access_other_environment(
    service_setup,
):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        params={
            "environment_id": str(
                service_setup["production"].id
            ),
        },
        headers={
            "X-API-Key": service_setup["env_raw"],
        },
    )

    assert response.status_code == 404


def test_organization_key_can_list_multiple_environments(
    service_setup,
):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        headers={
            "X-API-Key": service_setup["org_raw"],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3

    returned_environment_ids = {
        item["environment_id"]
        for item in result["items"]
    }

    assert returned_environment_ids == {
        str(service_setup["development"].id),
        str(service_setup["production"].id),
    }


def test_organization_key_can_filter_by_environment(service_setup):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        params={
            "environment_id": str(
                service_setup["production"].id
            ),
        },
        headers={
            "X-API-Key": service_setup["org_raw"],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 1
    assert result["items"][0]["environment_id"] == str(
        service_setup["production"].id
    )


def test_services_endpoint_prevents_cross_tenant_access(
    service_setup,
):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        params={
            "environment_id": str(
                service_setup["other_environment"].id
            ),
        },
        headers={
            "X-API-Key": service_setup["org_raw"],
        },
    )

    assert response.status_code == 404


def test_services_endpoint_enforces_api_key_scope(service_setup):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        headers={
            "X-API-Key": service_setup["restricted_raw"],
        },
    )

    assert response.status_code == 403


def test_services_endpoint_supports_pagination(service_setup):
    client = service_setup["client"]

    response = client.get(
        "/api/v1/services",
        params={
            "limit": 1,
            "offset": 1,
        },
        headers={
            "X-API-Key": service_setup["org_raw"],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3
    assert result["limit"] == 1
    assert result["offset"] == 1
    assert len(result["items"]) == 1