from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.telemetry import (
    LogBatch,
    MetricBatch,
    TraceBatch,
)


def test_valid_log_batch():
    batch = LogBatch(
        service_id=uuid4(),
        records=[
            {
                "level": "ERROR",
                "message": "Payment failed",
                "timestamp": "2026-11-24T01:30:00Z",
            }
        ],
    )

    assert len(batch.records) == 1
    assert batch.records[0].level == "ERROR"


def test_invalid_log_level_is_rejected():
    with pytest.raises(ValidationError):
        LogBatch(
            service_id=uuid4(),
            records=[
                {
                    "level": "UNKNOWN",
                    "message": "Test",
                    "timestamp": "2026-11-24T01:30:00Z",
                }
            ],
        )


def test_naive_log_timestamp_is_rejected():
    with pytest.raises(ValidationError):
        LogBatch(
            service_id=uuid4(),
            records=[
                {
                    "level": "INFO",
                    "message": "Test",
                    "timestamp": "2026-11-24T01:30:00",
                }
            ],
        )


def test_metric_rejects_nan():
    with pytest.raises(ValidationError):
        MetricBatch(
            service_id=uuid4(),
            records=[
                {
                    "metric_name": "cpu_usage",
                    "value": float("nan"),
                    "timestamp": "2026-11-24T01:30:00Z",
                }
            ],
        )


def test_trace_end_cannot_precede_start():
    with pytest.raises(ValidationError):
        TraceBatch(
            service_id=uuid4(),
            records=[
                {
                    "trace_id": "a" * 32,
                    "span_id": "b" * 16,
                    "operation_name": "process_payment",
                    "started_at": "2026-11-24T02:00:00Z",
                    "ended_at": "2026-11-24T01:00:00Z",
                }
            ],
        )


def test_empty_batch_is_rejected():
    with pytest.raises(ValidationError):
        LogBatch(
            service_id=uuid4(),
            records=[],
        )


def test_batch_over_500_records_is_rejected():
    records = [
        {
            "level": "INFO",
            "message": "Test",
            "timestamp": "2026-11-24T01:30:00Z",
        }
        for _ in range(501)
    ]

    with pytest.raises(ValidationError):
        LogBatch(service_id=uuid4(), records=records)
