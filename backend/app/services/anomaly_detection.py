
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from statistics import fmean, pstdev

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.intelligence import Anomaly
from app.models.telemetry import MetricPoint
from app.services.ingestion import resolve_authorized_service


def calculate_severity(z_score: float) -> str | None:
    if z_score >= 6:
        return "CRITICAL"
    if z_score >= 4:
        return "HIGH"
    if z_score >= 3:
        return "MEDIUM"
    if z_score >= 2:
        return "LOW"
    return None


def build_series_key(metric_name: str, labels: dict) -> str:
    canonical_labels = json.dumps(
        labels or {},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )

    raw_key = f"{metric_name}:{canonical_labels}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def analyze_metrics(
    db: Session,
    api_key,
    service_id,
    window_minutes: int = 5,
    baseline_minutes: int = 60,
    min_samples: int = 5,
):
    if window_minutes < 1 or baseline_minutes <= window_minutes:
        raise ValueError("Invalid detection or baseline window")

    if min_samples < 3:
        raise ValueError("At least three baseline samples are required")

    service = resolve_authorized_service(db, api_key, service_id)

    now = datetime.now(timezone.utc)
    detection_start = now - timedelta(minutes=window_minutes)
    baseline_start = detection_start - timedelta(
        minutes=baseline_minutes
    )

    statement = (
        select(MetricPoint)
        .where(
            MetricPoint.organization_id == api_key.organization_id,
            MetricPoint.environment_id == service.environment_id,
            MetricPoint.service_id == service.id,
            MetricPoint.recorded_at >= baseline_start,
            MetricPoint.recorded_at < now,
        )
        .order_by(MetricPoint.recorded_at.asc())
    )

    points = list(db.scalars(statement).all())

    # Keep different metric names and label combinations separate.
    grouped = {}

    for point in points:
        series_key = build_series_key(
            point.metric_name,
            point.labels or {},
        )
        grouped.setdefault(series_key, []).append(point)

    # Load existing anomalies in the detection window so reruns
    # don't create duplicates for the same metric data point.
    existing_statement = select(Anomaly).where(
        Anomaly.organization_id == api_key.organization_id,
        Anomaly.service_id == service.id,
        Anomaly.anomaly_type == "METRIC_DEVIATION",
        Anomaly.detected_at >= detection_start,
        Anomaly.detected_at < now,
    )

    existing_anomalies = db.scalars(existing_statement).all()

    existing_keys = {
        (
            anomaly.detected_at,
            (anomaly.details or {}).get("series_key"),
        )
        for anomaly in existing_anomalies
    }

    created_anomalies = []
    skipped_insufficient_data = 0

    for series_key, series_points in grouped.items():
        baseline_points = [
            point
            for point in series_points
            if point.recorded_at < detection_start
        ]

        detection_points = [
            point
            for point in series_points
            if point.recorded_at >= detection_start
        ]

        if not detection_points:
            continue

        if len(baseline_points) < min_samples:
            skipped_insufficient_data += 1
            continue

        # Evaluate the latest point in the current detection window.
        observed = max(
            detection_points,
            key=lambda point: point.recorded_at,
        )

        baseline_values = [
            point.value for point in baseline_points
        ]

        baseline_mean = fmean(baseline_values)
        baseline_stddev = pstdev(baseline_values)

        difference = observed.value - baseline_mean

        # A constant baseline has zero standard deviation.
        # A changed value against that baseline is treated as
        # a critical deviation instead of dividing by zero.
        if math.isclose(baseline_stddev, 0.0, abs_tol=1e-12):
            if math.isclose(difference, 0.0, abs_tol=1e-12):
                continue
            z_score = 6.0
        else:
            z_score = abs(difference) / baseline_stddev

        severity = calculate_severity(z_score)

        if severity is None:
            continue

        duplicate_key = (observed.recorded_at, series_key)

        if duplicate_key in existing_keys:
            continue

        score = min(z_score / 6.0, 1.0)

        direction = "above" if difference > 0 else "below"

        summary = (
            f"{observed.metric_name} is {z_score:.2f} standard "
            f"deviations {direction} its historical baseline."
        )

        details = {
            "metric_name": observed.metric_name,
            "metric_point_id": str(observed.id),
            "series_key": series_key,
            "observed_value": observed.value,
            "unit": observed.unit,
            "baseline_mean": baseline_mean,
            "baseline_stddev": baseline_stddev,
            "z_score": z_score,
            "direction": direction,
            "sample_count": len(baseline_values),
            "labels": observed.labels or {},
            "baseline_start": baseline_start.isoformat(),
            "baseline_end": detection_start.isoformat(),
            "detection_window_minutes": window_minutes,
            "baseline_window_minutes": baseline_minutes,
        }

        anomaly = Anomaly(
            organization_id=api_key.organization_id,
            environment_id=service.environment_id,
            service_id=service.id,
            anomaly_type="METRIC_DEVIATION",
            severity=severity,
            score=score,
            summary=summary,
            detected_at=observed.recorded_at,
            details=details,
        )

        db.add(anomaly)
        created_anomalies.append(anomaly)

        # Prevent duplicate creation within this same analysis run.
        existing_keys.add(duplicate_key)

    try:
        db.commit()

        for anomaly in created_anomalies:
            db.refresh(anomaly)

    except Exception:
        db.rollback()
        raise

    return {
        "created": len(created_anomalies),
        "skipped_insufficient_data": skipped_insufficient_data,
        "anomalies": created_anomalies,
    }
