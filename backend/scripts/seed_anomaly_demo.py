
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.database.session import SessionLocal
from app.models.identity import Organization
from app.models.resources import Environment, Service
from app.models.telemetry import MetricPoint
from app.models.intelligence import Anomaly


DEMO_METRICS = {
    "tracewise_anomaly_demo_low": 13.6,
    "tracewise_anomaly_demo_medium": 15.0,
    "tracewise_anomaly_demo_high": 16.5,
    "tracewise_anomaly_demo_critical": 19.0,
}

BASELINE_VALUES = [8.0, 9.0, 10.0, 11.0, 12.0]


def seed_anomaly_demo_data():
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

        service = db.scalar(
            select(Service).where(
                Service.organization_id == organization.id,
                Service.environment_id == environment.id,
                Service.slug == "demo-api",
            )
        )

        if service is None:
            raise RuntimeError("Demo service not found")

        now = datetime.now(timezone.utc)

        # Remove only the previous dedicated demo dataset.
        for metric_name in DEMO_METRICS:
            db.execute(
                delete(MetricPoint).where(
                    MetricPoint.service_id == service.id,
                    MetricPoint.metric_name == metric_name,
                )
            )

            db.execute(
                delete(Anomaly).where(
                    Anomaly.service_id == service.id,
                    Anomaly.anomaly_type == "METRIC_DEVIATION",
                    Anomaly.summary.like(f"{metric_name} is %"),
                )
            )

        inserted = 0

        for metric_name, latest_value in DEMO_METRICS.items():

            # Historical baseline: five samples, ten minutes apart.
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
                        labels={"source": "anomaly-demo"},
                    )
                )
                inserted += 1

            # Recent abnormal observation.
            db.add(
                MetricPoint(
                    organization_id=organization.id,
                    environment_id=environment.id,
                    service_id=service.id,
                    metric_name=metric_name,
                    value=latest_value,
                    unit="ms",
                    recorded_at=now - timedelta(minutes=1),
                    labels={"source": "anomaly-demo"},
                )
            )
            inserted += 1

        db.commit()

        print("Anomaly demonstration data seeded successfully.")
        print(f"Service: {service.name}")
        print(f"Service ID: {service.id}")
        print(f"Metric points inserted: {inserted}")
        print("Four metric series created.")
        print("Expected detections: LOW, MEDIUM, HIGH, CRITICAL")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_anomaly_demo_data()
