# Backend Guide — Read This to Rebuild Your Mental Model

This guide is intended as a patient refresher. Read one section at a time and open the named files in VS Code as you go.

The goal is not to memorize every function. It is to understand how a request moves through TraceWise, how data is stored, and how the reliability-intelligence workflows build on that data.

## 1. Start the application from the entry point

Open `backend/app/main.py`.

This file creates the FastAPI application, configures application-level behavior such as CORS, and registers the versioned API routers.

The route modules define HTTP behavior. They validate and authorize requests, then call service functions for the actual work.

Useful files:

- `app/main.py`
- `app/api/v1/health.py`
- `app/api/v1/ingestion.py`
- `app/api/v1/telemetry_query.py`
- `app/api/v1/services.py`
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

The important separation is:

- The router handles HTTP behavior.
- Security dependencies authenticate and authorize.
- Pydantic schemas validate request data.
- The service implements the domain operation.
- SQLAlchemy models represent persisted data.

Read in this order:

- `app/api/v1/ingestion.py`
- `app/core/security.py`
- `app/schemas/telemetry.py`
- `app/services/ingestion.py`
- `app/models/telemetry.py`

## 3. Identity, authentication, and authorization

An API key is not just a password string. The stored record includes a lookup prefix, hash, organization, optional environment, scopes, expiry, and revocation information.

Important distinction:

- **Authentication:** Is this a valid API key?
- **Authorization:** Is this key allowed to perform this operation and access this resource?

The organization comes from the authenticated key, not from a client-supplied organization field. Environment-scoped keys cannot cross into another environment.

Endpoints also require the appropriate scopes. For example:

- `metrics:write` for metric ingestion.
- `logs:write` for log ingestion.
- `traces:write` for trace ingestion.
- `services:read` for service listing.
- `metrics:read`, `logs:read`, and `traces:read` for telemetry queries.
- `incidents:read` and `anomalies:read` for their corresponding read operations.

Read:

- `app/core/security.py`
- `app/services/api_keys.py`
- `app/models/resources.py`
- `app/models/identity.py`

Never expose raw API keys in logs, screenshots, documentation, or source control.

## 4. Database and migrations

SQLAlchemy models describe the current desired structure. Alembic migration files describe how a database moves between schema versions.

Read:

- `app/database/base.py`
- `app/database/session.py`
- `app/models/`
- `migrations/env.py`
- `migrations/versions/`

Do not edit an old migration casually after it has been applied to a shared database. Create a new migration for a new schema change.

When a database model changes, check whether a migration is required and verify that the model and migration remain consistent.

## 5. Telemetry types

TraceWise handles three primary telemetry types.

- **Log:** A timestamped event with a severity/level, message, and attributes.
- **Metric:** A numeric measurement at a time, with a metric name, optional unit, and labels.
- **Trace span:** One timed operation within a distributed trace. A trace can contain multiple spans connected by parent span IDs.

The three types answer different questions:

- Logs: What event was recorded?
- Metrics: How did a measurable value change?
- Traces: Which operations participated in a request, and how were they related?

Ingestion endpoints:

- `POST /api/v1/ingest/logs`
- `POST /api/v1/ingest/metrics`
- `POST /api/v1/ingest/traces`

Ingestion reliability rules include:

- Batch size is bounded.
- Payloads are strictly validated.
- Metadata and attributes are constrained.
- Organization and environment ownership are enforced.
- Failed batches are rolled back.
- Logs and metrics are append-only.
- Duplicate trace-span identities return HTTP 409, and the affected trace batch is rolled back.

Read:

- `app/schemas/telemetry.py`
- `app/services/ingestion.py`
- `app/models/telemetry.py`
- `app/api/v1/ingestion.py`

## 6. Telemetry querying

Read:

- `app/api/v1/telemetry_query.py`
- `app/services/telemetry_query.py`
- `app/schemas/telemetry_query.py`

TraceWise exposes read endpoints for the three telemetry types:

- `GET /api/v1/telemetry/logs`
- `GET /api/v1/telemetry/metrics`
- `GET /api/v1/telemetry/traces`

Queries require a service ID and support time filters and pagination. Additional filters are available for relevant fields, such as log level, metric name, trace ID, and trace status.

The query service applies organization and service authorization before returning records. It calculates the total matching record count separately from the current page of results.

This distinction matters:

- `total` represents the number of matching records.
- `limit` controls the maximum number returned in one response.
- `offset` controls where the page begins.

The frontend uses these endpoints to populate telemetry views, recent logs, and metric/trace activity. The dashboard's displayed totals are based on backend responses, not hardcoded sample values.

## 7. Services and resource authorization

Read:

- `app/api/v1/services.py`
- `app/services/services.py`
- `app/schemas/service.py`
- `app/models/resources.py`

The service-list endpoint is:

`GET /api/v1/services`

It requires `services:read` and supports environment filtering and pagination.

An environment-scoped API key is restricted to its own environment. An organization-scoped key can access permitted environments within its organization.

The service query must never return resources from another organization or an unauthorized environment.

The frontend uses this endpoint to populate the monitored-services view and provide service context for telemetry and investigation screens.

## 8. Anomaly detection

Read `app/services/anomaly_detection.py`.

The detector:

1. Loads metric points for an authorized service and time interval.
2. Separates metric series by metric name and labels.
3. Splits points into a baseline interval and a recent detection interval.
4. Requires enough baseline samples.
5. Calculates baseline mean and population standard deviation.
6. Compares the latest detection-window point with the baseline.
7. Converts the absolute Z-score to a severity.
8. Avoids creating a duplicate anomaly for the same observed point/series.

The configured severity thresholds are:

| Absolute Z-score | Severity |
|---|---|
| 2 or greater | LOW |
| 3 or greater | MEDIUM |
| 4 or greater | HIGH |
| 6 or greater | CRITICAL |

The Z-score is a measure of distance from the baseline in standard-deviation units. It is not a probability that an incident will occur.

Read the detection tests as well as the service implementation. They help explain edge cases such as insufficient samples and zero-variance baselines.

## 9. Incident correlation

Read `app/services/incident_correlation.py`.

The correlator groups eligible open anomalies for one service by time proximity. A group must satisfy the minimum anomaly count.

It can:

- Create a new incident.
- Attach eligible new anomalies to an existing active incident.
- Avoid duplicate incident creation.
- Avoid duplicate evidence.
- Escalate incident severity when appropriate.
- Preserve the existing incident lifecycle status.
- Avoid silently reopening resolved or closed incidents.

It also protects concurrent operations using database locking and constraints.

Remember: correlation means the observations are related under the configured rules. It does not establish a causal relationship.

## 10. Service dependencies

Read:

- `app/services/service_dependencies.py`
- `app/models/telemetry.py`
- `docs/SERVICE_DEPENDENCIES.md`

An edge `A -> B` means A calls B.

For example:

`checkout-api -> orders-database`

If A has symptoms, B may be a relevant upstream dependency. The graph is contextual evidence, not causal proof.

Dependency relationships are environment-aware. A relationship must not accidentally connect resources from unrelated organizations or environments.

The frontend dependency view allows users to inspect and manage these relationships.

## 11. Root-cause ranking

Read:

- `app/services/root_cause_ranking.py`
- `docs/ROOT_CAUSE_RANKING.md`

The ranker combines four weighted signals:

- Temporal precedence: 0.25
- Dependency relevance: 0.35
- Severity: 0.25
- Evidence coverage: 0.15

Conceptually:

```text
score =
    0.25 * temporal
  + 0.35 * dependency
  + 0.25 * severity
  + 0.15 * coverage
```

The score is deterministic and heuristic. It is not calibrated as a probability.

The implementation also accounts for contextual evidence separately from direct incident evidence. It currently considers direct dependency neighbors rather than unrestricted multi-hop causal analysis.

The system should explain why a service ranks highly and what evidence supports the ranking. A high score is a candidate ranking, not confirmation of root cause.

## 12. Evidence, timeline, and summary

Read:

- `app/services/investigation_timeline.py`
- `app/services/investigation_summary.py`
- `app/schemas/investigation_timeline.py`
- `app/schemas/investigation_summary.py`

Keep original incident evidence (`ANOMALY`) separate from contextual observations (`ANOMALY_CONTEXT`).

The investigation timeline combines recorded events and evidence into a chronological view. The investigation summary presents the ranked candidates and supporting explanations.

The frontend investigation workspace brings together:

- Incident details.
- Timeline events.
- Original and contextual anomaly evidence.
- Root-cause candidates and ranking factors.
- Lifecycle history.

A good investigation interface must make the distinction between recorded facts and contextual observations visible.

## 13. Incident lifecycle and audit history

Read:

- `app/services/incident_lifecycle.py`
- `app/api/v1/incidents.py`
- `app/models/intelligence.py`

Lifecycle transitions change incident status under explicit rules and append an `IncidentEvent`.

The supported operations include:

- Acknowledge.
- Investigate.
- Resolve.
- Reopen.
- Close.

Root-cause investigation and lifecycle status transitions are separate operations.

The route `/incidents/{id}/investigate` performs root-cause analysis.

The route `/incidents/{id}/lifecycle/investigate` changes the incident lifecycle status.

This distinction is important. Do not merge the two operations or accidentally change the existing root-cause endpoint.

## 14. Frontend integration

The React frontend communicates with the backend through a centralized Axios client.

The API client handles:

- Backend base URL configuration.
- Attaching the `X-API-Key` header when connected.
- Clearing the in-memory API key when disconnected.

The dashboard consumes backend endpoints for services, incidents, anomalies, and telemetry. Individual views provide the corresponding monitoring and investigation workflows.

When debugging frontend behavior, trace the request through these layers:

1. The page or component.
2. The API function in the frontend API client.
3. The HTTP request and response.
4. The FastAPI router.
5. The service function.
6. The database query or operation.

This makes it easier to determine whether a problem is in presentation, API communication, authorization, business logic, or persistence.

## 15. Suggested refresher sequence

Do not try to reread the entire repository in one sitting.

1. `main.py` and router registration.
2. API-key security and tenant boundaries.
3. Telemetry schemas, ingestion, and models.
4. Telemetry query endpoints.
5. Services endpoint and resource authorization.
6. Anomaly detection.
7. Incident correlation.
8. Service dependency graph.
9. Root-cause ranking.
10. Timeline and summary.
11. Incident lifecycle and audit history.
12. Frontend API integration.
13. Tests for each feature.

After each section, explain the flow aloud or draw it. Then run the related tests.

## 16. Running the backend tests

Run the test suite from the `backend` directory with the virtual environment activated:

```cmd
cd /d C:\Users\HP\Desktop\Projects\TraceWise\backend
.venv\Scripts\activate.bat
python -m pytest -q
```

The `pytest.ini` file configures the backend test path so that imports resolve correctly when tests are run from this directory.

For focused testing, specify the relevant test file:

```cmd
python -m pytest tests/test_services.py -q
```

Use the full suite after a feature change to catch regressions across modules.

Do not assume a feature is working just because the application starts. Verify the relevant endpoint, authorization behavior, database effects, and tests.