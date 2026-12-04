
from datetime import datetime, timezone

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment
from app.services.api_keys import generate_api_key


DEV_SCOPES = [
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
]


def create_dev_key():
    db = SessionLocal()

    try:
        # Find our existing development organization.
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == "tracewise-local"
            )
        )

        if organization is None:
            raise RuntimeError("TraceWise development organization not found.")

        # Find its development environment.
        environment = db.scalar(
            select(Environment).where(
                Environment.organization_id == organization.id,
                Environment.slug == "development",
            )
        )

        if environment is None:
            raise RuntimeError("Development environment not found.")

        # Generate a fresh key.
        raw_key, key_prefix, key_hash = generate_api_key()

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

        new_key = APIKey(
            organization_id=organization.id,
            environment_id=environment.id,
            name=f"TraceWise development key {timestamp}",
            key_prefix=key_prefix,
            key_hash=key_hash,
            scopes=DEV_SCOPES,
        )

        db.add(new_key)
        db.commit()

        print("\nDevelopment API key created successfully.")
        print("Key name:", new_key.name)
        print("Key prefix:", key_prefix)
        print("Scopes:", DEV_SCOPES)
        print("\nFULL API KEY — SAVE THIS PRIVATELY:")
        print(raw_key)
        print("\nThis is the only time the full key will be displayed.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_dev_key()
