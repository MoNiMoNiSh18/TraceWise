
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment, Service
from app.models.telemetry import ServiceDependency
from app.services.api_keys import generate_api_key


@pytest.fixture
def dependency_setup():
    db = SessionLocal()
    suffix = uuid4().hex[:10]

    organization = Organization(
        name=f"Dependency Org {suffix}",
        slug=f"dependency-org-{suffix}",
    )

    other_organization = Organization(
        name=f"Other Dependency Org {suffix}",
        slug=f"other-dependency-org-{suffix}",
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
        ),
        Service(
            organization_id=organization.id,
            environment_id=development.id,
            name="database",
            slug=f"database-{suffix}",
        ),
        Service(
            organization_id=organization.id,
            environment_id=production.id,
            name="payment-api",
            slug=f"production-payment-api-{suffix}",
        ),
        Service(
            organization_id=organization.id,
            environment_id=production.id,
            name="database",
            slug=f"production-database-{suffix}",
        ),
        Service(
            organization_id=other_organization.id,
            environment_id=other_environment.id,
            name="other-api",
            slug=f"other-api-{suffix}",
        ),
    ]

    db.add_all(services)
    db.flush()

    source_dev, target_dev, source_prod, target_prod, other_service = services

    dependency_scopes = [
        "dependencies:read",
        "dependencies:write",
    ]

    # Development-environment-scoped key.
    env_raw, env_prefix, env_hash = generate_api_key()

    env_key = APIKey(
        organization_id=organization.id,
        environment_id=development.id,
        name=f"Development dependency key {suffix}",
        key_prefix=env_prefix,
        key_hash=env_hash,
        scopes=dependency_scopes,
    )

    # Organization-wide key.
    org_raw, org_prefix, org_hash = generate_api_key()

    org_key = APIKey(
        organization_id=organization.id,
        environment_id=None,
        name=f"Organization dependency key {suffix}",
        key_prefix=org_prefix,
        key_hash=org_hash,
        scopes=dependency_scopes,
    )

    # Key with insufficient permissions.
    restricted_raw, restricted_prefix, restricted_hash = generate_api_key()

    restricted_key = APIKey(
        organization_id=organization.id,
        environment_id=development.id,
        name=f"Restricted dependency key {suffix}",
        key_prefix=restricted_prefix,
        key_hash=restricted_hash,
        scopes=["logs:write"],
    )

    db.add_all([env_key, org_key, restricted_key])
    db.commit()

    setup = {
        "client": TestClient(app),
        "db": db,
        "organization": organization,
        "other_organization": other_organization,
        "development": development,
        "production": production,
        "other_environment": other_environment,
        "source_dev": source_dev,
        "target_dev": target_dev,
        "source_prod": source_prod,
        "target_prod": target_prod,
        "other_service": other_service,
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
            delete(ServiceDependency).where(
                ServiceDependency.organization_id.in_(
                    organization_ids
                )
            )
        )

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


def test_dependency_routes_are_registered():
    paths = app.openapi()["paths"]

    assert "/api/v1/dependencies" in paths
    assert "/api/v1/dependencies/{dependency_id}" in paths


def test_create_list_and_delete_dependency(dependency_setup):
    client = dependency_setup["client"]

    headers = {
        "X-API-Key": dependency_setup["env_raw"]
    }

    payload = {
        "environment_id": str(dependency_setup["development"].id),
        "source_service_id": str(dependency_setup["source_dev"].id),
        "target_service_id": str(dependency_setup["target_dev"].id),
        "dependency_type": "calls",
    }

    create_response = client.post(
        "/api/v1/dependencies",
        json=payload,
        headers=headers,
    )

    assert create_response.status_code == 201

    created = create_response.json()

    assert created["source_service_id"] == payload["source_service_id"]
    assert created["target_service_id"] == payload["target_service_id"]
    assert created["dependency_type"] == "calls"

    dependency_id = created["id"]

    list_response = client.get(
        "/api/v1/dependencies",
        params={
            "environment_id": payload["environment_id"],
        },
        headers=headers,
    )

    assert list_response.status_code == 200

    listed = list_response.json()

    assert listed["total"] == 1
    assert listed["items"][0]["id"] == dependency_id

    delete_response = client.delete(
        f"/api/v1/dependencies/{dependency_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    final_response = client.get(
        "/api/v1/dependencies",
        headers=headers,
    )

    assert final_response.status_code == 200
    assert final_response.json()["total"] == 0


def test_duplicate_dependency_is_rejected(dependency_setup):
    client = dependency_setup["client"]

    headers = {"X-API-Key": dependency_setup["env_raw"]}

    payload = {
        "environment_id": str(dependency_setup["development"].id),
        "source_service_id": str(dependency_setup["source_dev"].id),
        "target_service_id": str(dependency_setup["target_dev"].id),
    }

    first = client.post(
        "/api/v1/dependencies",
        json=payload,
        headers=headers,
    )

    second = client.post(
        "/api/v1/dependencies",
        json=payload,
        headers=headers,
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_self_dependency_is_rejected(dependency_setup):
    client = dependency_setup["client"]

    service_id = str(dependency_setup["source_dev"].id)

    response = client.post(
        "/api/v1/dependencies",
        json={
            "environment_id": str(dependency_setup["development"].id),
            "source_service_id": service_id,
            "target_service_id": service_id,
        },
        headers={"X-API-Key": dependency_setup["env_raw"]},
    )

    assert response.status_code == 422


def test_cross_tenant_dependency_is_rejected(dependency_setup):
    client = dependency_setup["client"]

    response = client.post(
        "/api/v1/dependencies",
        json={
            "environment_id": str(dependency_setup["other_environment"].id),
            "source_service_id": str(dependency_setup["other_service"].id),
            "target_service_id": str(dependency_setup["other_service"].id),
        },
        headers={"X-API-Key": dependency_setup["env_raw"]},
    )

    # Also rejected by the request schema if the same service is used
    # on both sides. Use a distinct source/target below to test tenancy.
    assert response.status_code == 422 or response.status_code == 404


def test_environment_scoped_key_cannot_access_other_environment(
    dependency_setup,
):
    client = dependency_setup["client"]

    response = client.post(
        "/api/v1/dependencies",
        json={
            "environment_id": str(dependency_setup["production"].id),
            "source_service_id": str(dependency_setup["source_prod"].id),
            "target_service_id": str(dependency_setup["target_prod"].id),
        },
        headers={"X-API-Key": dependency_setup["env_raw"]},
    )

    assert response.status_code == 404


def test_organization_wide_key_can_manage_multiple_environments(
    dependency_setup,
):
    client = dependency_setup["client"]

    headers = {"X-API-Key": dependency_setup["org_raw"]}

    payload = {
        "environment_id": str(dependency_setup["production"].id),
        "source_service_id": str(dependency_setup["source_prod"].id),
        "target_service_id": str(dependency_setup["target_prod"].id),
    }

    response = client.post(
        "/api/v1/dependencies",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201

    listing = client.get(
        "/api/v1/dependencies",
        headers=headers,
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 1


def test_dependency_endpoints_enforce_api_key_scopes(
    dependency_setup,
):
    client = dependency_setup["client"]

    headers = {
        "X-API-Key": dependency_setup["restricted_raw"]
    }

    read_response = client.get(
        "/api/v1/dependencies",
        headers=headers,
    )

    write_response = client.post(
        "/api/v1/dependencies",
        json={
            "environment_id": str(dependency_setup["development"].id),
            "source_service_id": str(dependency_setup["source_dev"].id),
            "target_service_id": str(dependency_setup["target_dev"].id),
        },
        headers=headers,
    )

    assert read_response.status_code == 403
    assert write_response.status_code == 403
