
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import Environment, Service
from app.models.telemetry import MetricPoint


BASELINE_VALUES = [8.0, 9.0, 10.0, 11.0, 12.0]

# These values reproduce the four anomaly severity levels
# from the original anomaly demonstration.
LATEST_VALUES = {
    "low": 13.6,
    "medium": 15.0,
    "high": 16.5,
    "critical": 19.0,
}

SERVICE_SLUGS = ["demo-api", "demo-database"]

SOURCE_LABEL = "multiservice-root-cause-demo"


def seed_service_metrics(db, organization, environment, service, now):
    inserted = 0

    for level, latest_value in LATEST_VALUES.items():
        metric_name = (
            f"tracewise_multiservice_{service.slug}_{level}"
        )

        # Prevent accidental duplicate datasets on reruns.
        existing_count = db.scalar(
            select(func.count())
            .select_from(MetricPoint)
            .where(
                MetricPoint.service_id == service.id,
                MetricPoint.metric_name == metric_name,
                MetricPoint.labels["source"].as_string() == SOURCE_LABEL,
            )
        )

        if existing_count:
            raise RuntimeError(
                f"Dataset already exists for {service.slug}. "
                "Do not seed it again."
            )

        # Five historical baseline samples.
        for index, value in enumerate(BASELINE_VALUES):
            recorded_at = now - timedelta(
                minutes=50 - (index * 10)
            )

            db.add(
                MetricPoint(
                    organization_id=organization.id,
                    environment_id=environment.id,
                    service_id=service.id,
                    metric_name=metric_name,
                    value=value,
                    unit="ms",
                    recorded_at=recorded_at,
                    labels={"source": SOURCE_LABEL},
                )
            )
            inserted += 1

        # One recent abnormal sample.
        db.add(
            MetricPoint(
                organization_id=organization.id,
                environment_id=environment.id,
                service_id=service.id,
                metric_name=metric_name,
                value=latest_value,
                unit="ms",
                recorded_at=now - timedelta(minutes=1),
                labels={"source": SOURCE_LABEL},
            )
        )
        inserted += 1

    return inserted


def main():
    db = SessionLocal()

    try:
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == "tracewise-local"
            )
        )

        if organization is None:
            raise RuntimeError("Development organization not found.")

        environment = db.scalar(
            select(Environment).where(
                Environment.organization_id == organization.id,
                Environment.slug == "development",
            )
        )

        if environment is None:
            raise RuntimeError("Development environment not found.")

        services = {}

        for slug in SERVICE_SLUGS:
            service = db.scalar(
                select(Service).where(
                    Service.organization_id == organization.id,
                    Service.environment_id == environment.id,
                    Service.slug == slug,
                )
            )

            if service is None:
                raise RuntimeError(f"Service not found: {slug}")

            services[slug] = service

        # Both services use the exact same time anchor.
        now = datetime.now(timezone.utc)

        total_inserted = 0

        for slug, service in services.items():
            inserted = seed_service_metrics(
                db,
                organization,
                environment,
                service,
                now,
            )

            total_inserted += inserted

            print(f"\nService: {service.name}")
            print(f"Service ID: {service.id}")
            print(f"Metric points: {inserted}")

        db.commit()

        print("\nMulti-service dataset created successfully.")
        print(f"Total metric points: {total_inserted}")
        print("Services: demo-api, demo-database")
        print("Metric series: 8")
        print("Expected detections: 8 anomalies")
        print(f"Time anchor: {now.isoformat()}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
