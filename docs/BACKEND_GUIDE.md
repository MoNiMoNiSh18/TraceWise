# Backend Guide — Read This to Rebuild Your Mental Model

This guide is intended as a patient refresher. Read one section at a time and open the named files in VS Code as you go.

## 1. Start the application from the entry point

Open `backend/app/main.py`.

This file creates the FastAPI application and registers the routers. The route modules define HTTP behavior; they call service functions for the actual work.

Useful files:
- `app/main.py`
- `app/api/v1/health.py`
- `app/api/v1/ingestion.py`
- `app/api/v1/telemetry_query.py`
- `app/api/v1/anomalies.py`
- `app/api/v1/incidents.py`
- `app/api/v1/dependencies.py`
- `app/api/v1/root_causes.py`

## 2. Understand one request from beginning to end

Take `POST /api/v1/ingest/metrics` as an example:

1. The router receives a `MetricBatch`.
2. Pydantic validates the service ID and every record.
3. `Depends(require_scope("metrics:write"))` authenticates the API key and checks permission.
4. The router calls `store_metrics(...)`.
5. The service checks that the service belongs to the key's organization and permitted environment.
6. It converts request records into SQLAlchemy `MetricPoint` objects.
7. It commits the transaction.
8. The API returns the accepted-record count.

Read in this order:
- `app/api/v1/ingestion.py`
- `app/core/security.py`
- `app/schemas/telemetry.py`
- `app/services/ingestion.py`
- `app/models/telemetry.py`

## 3. Identity, authentication, and authorization

An API key is not just a password string. The stored record includes a lookup prefix, hash, organization, optional environment, scopes, expiry, and revocation information.

Important distinction:
- **Authentication:** is this a valid API key?
- **Authorization:** is this key allowed to perform this operation and access this resource?

The organization comes from the authenticated key, not from a client-supplied organization field. Environment-scoped keys cannot cross into another environment.

Read:
- `app/core/security.py`
- `app/services/api_keys.py`
- `app/models/resources.py`
- `app/models/identity.py`

## 4. Database and migrations

SQLAlchemy models describe the current desired structure. Alembic migration files describe how a database moves between schema versions.

Read:
- `app/database/base.py`
- `app/database/session.py`
- `app/models/`
- `migrations/env.py`
- `migrations/versions/`

Do not edit an old migration casually after it has been applied to a shared database. Create a new migration for a new schema change.

## 5. Telemetry types

- **Log:** a timestamped event with a severity/level, message, and attributes.
- **Metric:** a numeric measurement at a time, with a metric name, optional unit, and labels.
- **Trace span:** one timed operation within a distributed trace. A trace can contain multiple spans connected by parent span IDs.

The three types answer different questions:
- Logs: what event was recorded?
- Metrics: how did a measurable value change?
- Traces: which operations participated in a request and how were they related?

## 6. Anomaly detection

Read `app/services/anomaly_detection.py`.

The detector:
1. Loads metric points for an authorized service and time interval.
2. Separates metric series by metric name and labels.
3. Splits points into a baseline interval and a recent detection interval.
4. Requires enough baseline samples.
5. Calculates baseline mean and population standard deviation.
6. Compares the latest detection-window point with the baseline.
7. Converts the absolute Z-score to a severity.
8. avoids creating a duplicate anomaly for the same observed point/series.

The Z-score is a measure of distance from the baseline in standard-deviation units. It is not a probability that an incident will occur.

## 7. Incident correlation

Read `app/services/incident_correlation.py`.

The correlator groups eligible open anomalies for one service by time proximity. A group must satisfy the minimum anomaly count. It creates an incident or attaches eligible new anomalies to an existing active incident. It protects against duplicate evidence and handles concurrent requests using database locking and constraints.

Remember: correlation means the observations are related under the configured rules. It does not establish a causal relationship.

## 8. Service dependencies

Read:
- `app/services/service_dependencies.py`
- `app/models/telemetry.py`
- `docs/SERVICE_DEPENDENCIES.md`

An edge `A -> B` means A calls B. If A has symptoms, B may be a relevant upstream dependency. The graph is contextual evidence, not a causal proof.

## 9. Root-cause ranking

Read:
- `app/services/root_cause_ranking.py`
- `docs/ROOT_CAUSE_RANKING.md`

The ranker combines four weighted signals:
- Temporal precedence: 0.25
- Dependency relevance: 0.35
- Severity: 0.25
- Evidence coverage: 0.15

The score is deterministic and heuristic. It is not calibrated as a probability. The system must explain why a service ranks highly and what evidence supports the ranking.

## 10. Evidence, timeline, summary

Read:
- `app/services/investigation_timeline.py`
- `app/services/investigation_summary.py`
- `app/schemas/investigation_timeline.py`
- `app/schemas/investigation_summary.py`

Keep original incident evidence (`ANOMALY`) separate from contextual observations (`ANOMALY_CONTEXT`). A good investigation interface must make that distinction visible.

## 11. Incident lifecycle and audit history

Read:
- `app/services/incident_lifecycle.py`
- `app/api/v1/incidents.py`
- `app/models/intelligence.py`

Lifecycle transitions change incident status under explicit rules and append an `IncidentEvent`. Root-cause investigation and lifecycle status transition are separate operations. The route `/investigate` performs root-cause analysis; `/lifecycle/investigate` changes status.

## 12. Suggested refresher sequence

Do not try to reread the entire repository in one sitting.

1. `main.py` and router registration.
2. API-key security and tenant boundaries.
3. Telemetry schemas, ingestion, and models.
4. Telemetry query endpoints.
5. Anomaly detection.
6. Incident correlation.
7. Service dependency graph.
8. Root-cause ranking.
9. Timeline and summary.
10. Incident lifecycle and audit history.
11. Tests for each feature.

After each section, explain the flow aloud or draw it. Then run the related tests. Use `python -m pytest -q` for the full regression suite.
