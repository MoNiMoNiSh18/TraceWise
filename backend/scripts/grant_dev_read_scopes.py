from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import APIKey, Environment


def grant_dev_scopes():
    db = SessionLocal()

    try:
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == "tracewise-local"
            )
        )

        if organization is None:
            raise RuntimeError(
                "Development organization not found"
            )

        environment = db.scalar(
            select(Environment).where(
                Environment.organization_id == organization.id,
                Environment.slug == "development",
            )
        )

        if environment is None:
            raise RuntimeError(
                "Development environment not found"
            )

        # Select the newest active development key.
        api_key = db.scalar(
            select(APIKey)
            .where(
                APIKey.organization_id == organization.id,
                APIKey.environment_id == environment.id,
                APIKey.revoked_at.is_(None),
            )
            .order_by(
                APIKey.created_at.desc(),
                APIKey.id.desc(),
            )
            .limit(1)
        )

        if api_key is None:
            raise RuntimeError(
                "No active development API key found"
            )

        required_scopes = {
            "logs:read",
            "metrics:read",
            "traces:read",
            "anomalies:read",
            "anomalies:write",
            "incidents:read",
            "incidents:write",
            "dependencies:read",
            "dependencies:write",
        }

        existing_scopes = set(api_key.scopes or [])

        api_key.scopes = sorted(
            existing_scopes | required_scopes
        )

        db.commit()

        print("Development API key permissions updated.")
        print("Key name:", api_key.name)
        print("Key prefix:", api_key.key_prefix)
        print("Scopes:", api_key.scopes)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    grant_dev_scopes()
