
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import require_scope
from app.database.session import get_db
from app.models.resources import APIKey
from app.schemas.telemetry import (
    IngestionResponse,
    LogBatch,
    MetricBatch,
    TraceBatch,
)
from app.services.ingestion import (
    store_logs,
    store_metrics,
    store_traces,
)


router = APIRouter(prefix="/ingest", tags=["Telemetry Ingestion"])


@router.post("/logs", response_model=IngestionResponse)
def ingest_logs(
    batch: LogBatch,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("logs:write")),
):
    accepted = store_logs(db, api_key, batch)

    return IngestionResponse(accepted=accepted)


@router.post("/metrics", response_model=IngestionResponse)
def ingest_metrics(
    batch: MetricBatch,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("metrics:write")),
):
    accepted = store_metrics(db, api_key, batch)

    return IngestionResponse(accepted=accepted)


@router.post("/traces", response_model=IngestionResponse)
def ingest_traces(
    batch: TraceBatch,
    db: Session = Depends(get_db),
    api_key: APIKey = Depends(require_scope("traces:write")),
):
    accepted = store_traces(db, api_key, batch)

    return IngestionResponse(accepted=accepted)
