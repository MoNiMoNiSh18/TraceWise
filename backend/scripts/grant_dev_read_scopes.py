
from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment


def grant_read_scopes():
    db = SessionLocal()

    try:
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == "tracewise-local"
            )
        )

        if organization is None:
            raise RuntimeError("Development organization not found")

        environment = db.scalar(
            select(Environment).where(
                Environment.organization_id == organization.id,
                Environment.slug == "development",
            )
        )

        if environment is None:
            raise RuntimeError("Development environment not found")

        keys = db.scalars(
            select(APIKey).where(
                APIKey.organization_id == organization.id,
                APIKey.environment_id == environment.id,
                APIKey.name == "Local ingestion key - rotated",
                APIKey.revoked_at.is_(None),
            )
        ).all()

        if not keys:
            raise RuntimeError(
                "No active rotated development API key found"
            )

        # Permissions required by TraceWise.
        required_scopes = {
            "logs:read",
            "metrics:read",
            "traces:read",
            "anomalies:read",
            "anomalies:write",
        }

        for key in keys:
            existing_scopes = set(key.scopes or [])

            # Preserve existing permissions and add missing ones.
            key.scopes = sorted(existing_scopes | required_scopes)

        db.commit()

        print("Development API key permissions updated successfully.")

        for key in keys:
            print(f"Key: {key.name}")
            print(f"Prefix: {key.key_prefix}")
            print(f"Scopes: {key.scopes}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    grant_read_scopes()
