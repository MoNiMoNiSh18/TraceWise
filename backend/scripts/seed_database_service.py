from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import Environment, Service


def main():
    db = SessionLocal()

    try:
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == "tracewise-local"
            )
        )

        if organization is None:
            raise RuntimeError("TraceWise organization not found.")

        environment = db.scalar(
            select(Environment).where(
                Environment.organization_id == organization.id,
                Environment.slug == "development",
            )
        )

        if environment is None:
            raise RuntimeError("Development environment not found.")

        existing = db.scalar(
            select(Service).where(
                Service.organization_id == organization.id,
                Service.environment_id == environment.id,
                Service.slug == "demo-database",
            )
        )

        if existing:
            print("demo-database already exists.")
            print(f"Service ID: {existing.id}")
            return

        service = Service(
            organization_id=organization.id,
            environment_id=environment.id,
            name="demo-database",
            slug="demo-database",
            description="Demo database dependency for root-cause testing",
            service_type="database",
        )

        db.add(service)
        db.commit()
        db.refresh(service)

        print("Database service created successfully.")
        print(f"Name: {service.name}")
        print(f"Service ID: {service.id}")
        print(f"Organization: {service.organization_id}")
        print(f"Environment: {service.environment_id}")
        print(f"Type: {service.service_type}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()