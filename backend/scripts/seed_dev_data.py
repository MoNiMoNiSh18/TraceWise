
from datetime import datetime, timezone

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment, Service
from app.services.api_keys import generate_api_key


def seed_development_data():
    db = SessionLocal()

    try:
        # 1. Find or create the development organization.
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == "tracewise-local"
            )
        )

        if organization is None:
            organization = Organization(
                name="TraceWise Local",
                slug="tracewise-local",
            )
            db.add(organization)
            db.flush()

        # 2. Find or create the development environment.
        environment = db.scalar(
            select(Environment).where(
                Environment.organization_id == organization.id,
                Environment.name == "development",
            )
        )

        if environment is None:
            environment = Environment(
                organization_id=organization.id,
                name="development",
                slug="development",
                description="Local development environment",
            )
            db.add(environment)
            db.flush()

        # 3. Find or create a demo application service.
        service = db.scalar(
            select(Service).where(
                Service.organization_id == organization.id,
                Service.environment_id == environment.id,
                Service.name == "demo-api",
            )
        )

        if service is None:
            service = Service(
                organization_id=organization.id,
                environment_id=environment.id,
                name="demo-api",
                slug="demo-api",
                description="Demo application for telemetry ingestion",
                service_type="application",
            )
            db.add(service)
            db.flush()

        # 4. Generate a fresh API key.
        raw_key, key_prefix, key_hash = generate_api_key()

        timestamp = datetime.now(timezone.utc).strftime(
            "%Y%m%d-%H%M%S"
        )

        api_key = APIKey(
            organization_id=organization.id,
            environment_id=environment.id,
            name=f"Local ingestion key {timestamp}",
            key_prefix=key_prefix,
            key_hash=key_hash,
            scopes=[
                "logs:write",
                "metrics:write",
                "traces:write",
            ],
        )

        db.add(api_key)

        # 5. Save all changes in one transaction.
        db.commit()

        print("\nDevelopment data is ready!")
        print("--------------------------------")
        print(f"Organization: {organization.name}")
        print(f"Organization ID: {organization.id}")
        print(f"Environment: {environment.name}")
        print(f"Environment ID: {environment.id}")
        print(f"Service: {service.name}")
        print(f"Service ID: {service.id}")
        print(f"API key name: {api_key.name}")
        print(f"API key prefix: {api_key.key_prefix}")
        print(f"Scopes: {api_key.scopes}")
        print("--------------------------------")
        print("YOUR API KEY (save this securely):")
        print(raw_key)
        print("--------------------------------")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_development_data()
