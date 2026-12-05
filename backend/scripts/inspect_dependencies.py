from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.database.session import SessionLocal
from app.models.telemetry import ServiceDependency
from app.models.resources import Service


def main():
    db = SessionLocal()

    try:
        total = db.scalar(
            select(func.count()).select_from(ServiceDependency)
        )

        print("\n========== TRACEWISE DEPENDENCY INSPECTION ==========")
        print(f"Total dependency records: {total}")

        if not total:
            print("\nNo dependency records currently exist.")
            return

        source = aliased(Service)
        target = aliased(Service)

        statement = (
            select(
                ServiceDependency,
                source.name,
                source.environment_id,
                target.name,
                target.environment_id,
            )
            .join(
                source,
                source.id == ServiceDependency.source_service_id,
            )
            .join(
                target,
                target.id == ServiceDependency.target_service_id,
            )
            .where(
                ServiceDependency.organization_id == source.organization_id,
                ServiceDependency.organization_id == target.organization_id,
            )
            .order_by(ServiceDependency.discovered_at.desc())
        )

        rows = db.execute(statement).all()

        for dependency, source_name, source_env, target_name, target_env in rows:
            print("\n----------------------------------------")
            print(f"Dependency ID: {dependency.id}")
            print(f"Source service: {source_name}")
            print(f"Target service: {target_name}")
            print(f"Dependency type: {dependency.dependency_type}")
            print(f"Discovered at: {dependency.discovered_at}")
            print(f"Same environment: {source_env == target_env}")

        print("\n========== INSPECTION COMPLETE ==========")

    finally:
        db.close()


if __name__ == "__main__":
    main()