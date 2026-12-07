from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.resources import APIKey


DEV_KEY_ID = "f69a2970-0a8d-4fdb-9b21-35655cd2590a"

REQUIRED_SCOPES = [
    "dependencies:read",
    "dependencies:write",
]


def main():
    db = SessionLocal()

    try:
        api_key = db.scalar(
            select(APIKey).where(APIKey.id == DEV_KEY_ID)
        )

        if api_key is None:
            raise RuntimeError("Development API key not found.")

        if api_key.revoked_at is not None:
            raise RuntimeError("Development API key is revoked.")

        scopes = list(api_key.scopes or [])

        for scope in REQUIRED_SCOPES:
            if scope not in scopes:
                scopes.append(scope)

        api_key.scopes = scopes
        db.commit()

        print("Dependency scopes updated successfully.")
        print("Current scopes:")
        for scope in api_key.scopes:
            print(f"- {scope}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()