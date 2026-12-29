
from getpass import getpass

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models.identity import Organization
from app.models.resources import Environment, Service, APIKey
from app.services.api_keys import generate_api_key


SCOPES = [
    "services:read",
    "logs:read",
    "logs:write",
    "metrics:read",
    "metrics:write",
    "traces:read",
    "traces:write",
    "anomalies:read",
    "anomalies:write",
    "incidents:read",
    "incidents:write",
    "dependencies:read",
    "dependencies:write",
]


def main():
    database_url = getpass("Paste your Neon DIRECT connection string: ").strip()

    if database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://", "postgresql+psycopg://", 1
        )
    elif database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql+psycopg://", 1
        )

    engine = create_engine(database_url, pool_pre_ping=True)

    raw_key = None

    try:
        with Session(engine) as db:
            organization = db.scalar(
                select(Organization).where(
                    Organization.slug == "tracewise-production"
                )
            )

            if organization is None:
                organization = Organization(
                    name="TraceWise Production",
                    slug="tracewise-production",
                    plan="free",
                    is_active=True,
                )
                db.add(organization)
                db.flush()

            environment = db.scalar(
                select(Environment).where(
                    Environment.organization_id == organization.id,
                    Environment.slug == "production",
                )
            )

            if environment is None:
                environment = Environment(
                    organization_id=organization.id,
                    name="Production",
                    slug="production",
                    description="TraceWise public production environment",
                )
                db.add(environment)
                db.flush()

            service_definitions = [
                ("demo-api", "application", "TraceWise demo API service"),
                ("demo-database", "database", "TraceWise demo database service"),
            ]

            for name, service_type, description in service_definitions:
                service = db.scalar(
                    select(Service).where(
                        Service.organization_id == organization.id,
                        Service.environment_id == environment.id,
                        Service.name == name,
                    )
                )

                if service is None:
                    db.add(
                        Service(
                            organization_id=organization.id,
                            environment_id=environment.id,
                            name=name,
                            slug=name,
                            description=description,
                            service_type=service_type,
                        )
                    )

            existing_key = db.scalar(
                select(APIKey).where(
                    APIKey.organization_id == organization.id,
                    APIKey.environment_id == environment.id,
                    APIKey.name == "Production Dashboard",
                    APIKey.revoked_at.is_(None),
                )
            )

            if existing_key is not None:
                raise RuntimeError(
                    "A Production Dashboard key already exists. "
                    "No new key was created. Do not rerun this script."
                )

            raw_key, key_prefix, key_hash = generate_api_key()

            db.add(
                APIKey(
                    organization_id=organization.id,
                    environment_id=environment.id,
                    name="Production Dashboard",
                    key_prefix=key_prefix,
                    key_hash=key_hash,
                    scopes=SCOPES,
                )
            )

            db.commit()

            print("\nProduction workspace initialized successfully.")
            print(f"Organization: {organization.name}")
            print(f"Environment: {environment.name}")
            print("Services: demo-api, demo-database")
            print(f"API key prefix: {key_prefix}")
            print("\nYOUR NEW PRODUCTION API KEY (shown once):")
            print(raw_key)
            print("\nCopy it somewhere secure. Never commit it to GitHub.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
