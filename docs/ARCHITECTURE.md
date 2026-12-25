# TraceWise Architecture

## 1. Architectural style

TraceWise currently uses a **modular monolith**. One FastAPI application exposes versioned HTTP endpoints. The codebase separates routing, request/response contracts, domain/application logic, and persistence.

This keeps the MVP understandable and testable without introducing distributed-system complexity prematurely.

## 2. High-level component map

```text
Telemetry-producing applications
  |  HTTPS / JSON batches
  v
FastAPI routers (app/api/v1)
  |
  +--> API-key authentication (app/core/security.py)
  +--> Scope authorization
  +--> Pydantic validation (app/schemas)
  +--> Organization/environment/service authorization
  |
  v
Application services (app/services)
  |
  +--> ingestion.py
  +--> telemetry_query.py
  +--> anomaly_detection.py
  +--> incident_correlation.py
  +--> service_dependencies.py
  +--> root_cause_ranking.py
  +--> investigation_timeline.py
  +--> investigation_summary.py
  +--> incident_lifecycle.py
  |
  v
SQLAlchemy models (app/models)
  |
  v
PostgreSQL
```

## 3. Layer responsibilities

### API layer — `backend/app/api/v1/`

Defines HTTP routes, dependencies, status codes, query parameters, and response models. It should not become the home of complex business algorithms.

### Core — `backend/app/core/`

Contains application settings and security helpers. `require_scope(...)` ensures that the authenticated API key has the permission required by an endpoint.

### Schemas — `backend/app/schemas/`

Pydantic models define accepted request payloads and response contracts. Strict validation prevents malformed records from reaching persistence logic.

### Services — `backend/app/services/`

Contains the domain workflows: ingestion, querying, detection, correlation, dependency management, lifecycle transitions, summaries, timelines, and ranking.

### Models — `backend/app/models/`

SQLAlchemy ORM models describe database entities, indexes, uniqueness rules, checks, and foreign-key relationships.

### Migrations — `backend/migrations/`

Alembic version files evolve the database schema. A model change and a migration must stay consistent.

## 4. Tenant and environment boundaries

The authenticated API key supplies the organization identity. If the key is environment-scoped, the environment is also enforced. A client-supplied `service_id` is resolved only if it belongs to the permitted organization/environment.

The same scope must be applied to telemetry, anomalies, incidents, dependency relationships, and investigation data.

Database composite foreign keys reinforce valid organization/environment/resource relationships. They do not replace authorization filters in service queries.

## 5. Telemetry data flow

1. The client submits a log, metric, or trace batch.
2. FastAPI authenticates the `X-API-Key`.
3. Scope checks verify `logs:write`, `metrics:write`, or `traces:write`.
4. Pydantic validates the payload.
5. The ingestion service resolves the authorized service.
6. The service constructs tenant-owned ORM records.
7. The transaction commits as one batch.
8. On failure, the transaction rolls back.

Logs and metrics are append-only. Trace spans have a unique identity within organization, service, trace, and span. A duplicate trace span maps to HTTP 409 and the entire batch is rolled back.

## 6. Reliability-intelligence flow

### Detection

Metric observations are grouped by metric name and labels. Recent observations are compared with a historical baseline using mean, population standard deviation, and an absolute Z-score. A severity is assigned using configured thresholds.

### Correlation

Open anomalies for a service are selected within a lookback period. They are grouped by temporal proximity, then linked to incidents as evidence. Repeated and concurrent requests are guarded to avoid duplicate incidents/evidence. Eligible new anomalies can be attached to existing active incidents.

### Dependency context

A dependency edge is directed:

`source_service_id -> target_service_id`

The source is the caller/dependent service; the target is the called dependency. Example: `checkout-api -> orders-database`.

A dependency edge describes topology, not proof that the target caused a failure.

### Root-cause investigation

The ranker groups incident evidence and relevant contextual anomaly observations by service. It computes normalized factors and combines them with explicit weights:

`score = 0.25 * temporal + 0.35 * dependency + 0.25 * severity + 0.15 * coverage`

The result is a deterministic heuristic score, not a probability. Only direct dependency neighbors are considered by the current implementation.

### Evidence and explanation

- `ANOMALY`: original anomaly evidence attached to the incident.
- `ANOMALY_CONTEXT`: nearby observations added to provide context during investigation.

The timeline and summary expose recorded facts and ranking explanations. Context evidence must not be mislabeled as original incident evidence.

## 7. Incident lifecycle

Lifecycle operations are distinct from root-cause analysis:

- `POST /incidents/{id}/acknowledge`
- `POST /incidents/{id}/lifecycle/investigate`
- `POST /incidents/{id}/resolve`
- `POST /incidents/{id}/reopen`
- `POST /incidents/{id}/close`

Each valid transition creates an `IncidentEvent`. The root-cause operation remains `POST /incidents/{id}/investigate`.

## 8. Deliberate non-goals for the current MVP

Kafka, Kubernetes, microservices, distributed queues, and a complex event bus are not required for the current local MVP. Revisit them only when ingestion volume, throughput, reliability objectives, or deployment constraints demonstrate a need.
