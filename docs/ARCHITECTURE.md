# TraceWise Architecture

## 1. Architectural style

TraceWise uses a **modular monolith** architecture. A FastAPI application exposes versioned HTTP endpoints, while a React and TypeScript frontend provides the monitoring dashboard and investigation interface.

The backend separates routing, request/response contracts, application logic, and persistence. The frontend separates API communication, page-level functionality, reusable components, and presentation.

This architecture keeps the MVP understandable, testable, and deployable without introducing distributed-system complexity prematurely.

## 2. High-level component map

```text
Telemetry-producing applications
  | HTTPS / JSON batches
  v
FastAPI backend
  |
  +--> API-key authentication
  +--> Scope authorization
  +--> Pydantic validation
  +--> Organization/environment/service authorization
  |
  v
Application services
  |
  +--> Telemetry ingestion and querying
  +--> Anomaly detection
  +--> Incident correlation
  +--> Service dependency management
  +--> Root-cause ranking
  +--> Investigation timeline and summary
  +--> Incident lifecycle and audit history
  |
  v
SQLAlchemy ORM
  |
  v
PostgreSQL


React + TypeScript frontend
  |
  +--> Dashboard and platform overview
  +--> Services
  +--> Telemetry
  +--> Anomalies
  +--> Incidents
  +--> Dependencies
  +--> Incident investigation workspace
  |
  v
Axios API client
  |
  v
FastAPI versioned REST API
```

## 3. Technology stack

### Frontend

- React with TypeScript
- Vite
- Tailwind CSS v4
- React Router
- Axios
- Recharts
- Lucide React

### Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- Psycopg

### Database and development infrastructure

- PostgreSQL 17
- Docker Compose
- Pytest

## 4. Layer responsibilities

### Frontend — `frontend/src/`

Provides the user-facing monitoring and investigation experience.

The frontend communicates with the backend through a centralized Axios API client. API-key authentication is handled in application memory rather than browser local storage.

The dashboard consumes live backend data for services, incidents, anomalies, and telemetry. The incident investigation workspace presents timeline events, lifecycle history, root-cause candidates, and supporting evidence.

Frontend responsibilities include:

- Rendering backend data.
- Managing loading, error, and empty states.
- Supporting filtering and pagination where available.
- Providing incident investigation and lifecycle interactions.
- Keeping API communication separate from page presentation.

The frontend does not independently determine incident severity or root causes.

### API layer — `backend/app/api/v1/`

Defines HTTP routes, dependencies, status codes, query parameters, and response models.

It handles authentication and authorization dependencies before delegating domain workflows to application services. Complex business algorithms should remain outside the routing layer.

### Core — `backend/app/core/`

Contains application settings and security helpers. `require_scope(...)` ensures that the authenticated API key has the permission required by an endpoint.

### Schemas — `backend/app/schemas/`

Pydantic models define accepted request payloads and response contracts. Strict validation prevents malformed records from reaching persistence logic.

### Services — `backend/app/services/`

Contains domain workflows such as ingestion, querying, detection, correlation, dependency management, lifecycle transitions, investigation summaries, timelines, and ranking.

### Models — `backend/app/models/`

SQLAlchemy ORM models describe database entities, indexes, uniqueness rules, checks, and foreign-key relationships.

### Migrations — `backend/migrations/`

Alembic version files evolve the database schema. Model changes and database migrations must remain consistent.

## 5. Tenant and environment boundaries

The authenticated API key supplies the organization identity. If the key is environment-scoped, the environment is also enforced.

A client-supplied `service_id` is resolved only if it belongs to the permitted organization and environment.

The same authorization boundaries apply to telemetry, anomalies, incidents, dependency relationships, and investigation data.

Database composite foreign keys reinforce valid organization/environment/resource relationships. They do not replace authorization filters in service queries.

## 6. Frontend-to-backend communication

The frontend communicates with the backend through versioned REST endpoints under `/api/v1`.

The centralized API client manages the backend base URL and attaches the API key to authenticated requests using the `X-API-Key` header.

The authentication flow is:

1. The user supplies an API key through the frontend connection interface.
2. The frontend configures the API client with the supplied key.
3. The application verifies the connection by requesting protected backend data.
4. Successful authentication allows the dashboard to load its data.
5. Authentication failures are surfaced through the connection interface.
6. Disconnecting clears the in-memory API key.

The frontend does not persist the API key in local storage.

## 7. Telemetry data flow

1. The client submits a log, metric, or trace batch.
2. FastAPI authenticates the `X-API-Key`.
3. Scope checks verify `logs:write`, `metrics:write`, or `traces:write`.
4. Pydantic validates the payload.
5. The ingestion service resolves the authorized service.
6. The service constructs tenant-owned ORM records.
7. The transaction commits as one batch.
8. On failure, the transaction rolls back.

Logs and metrics are append-only. Trace spans have a unique identity within organization, service, trace, and span. A duplicate trace span maps to HTTP 409, and the entire trace batch is rolled back.

For dashboard queries, the backend applies organization, service, and applicable environment filters before returning records. Query endpoints support time ranges and pagination.

## 8. Reliability-intelligence flow

### Detection

Metric observations are grouped by metric name and labels. Recent observations are compared with a historical baseline using mean, population standard deviation, and an absolute Z-score.

A severity is assigned using configured thresholds:

| Absolute Z-score | Severity |
|---|---|
| 2 or greater | LOW |
| 3 or greater | MEDIUM |
| 4 or greater | HIGH |
| 6 or greater | CRITICAL |

Detection also applies minimum sample requirements and deduplication to reduce repeated anomaly creation.

### Correlation

Open anomalies for a service are selected within a lookback period. They are grouped by temporal proximity and linked to incidents as evidence.

Repeated and concurrent requests are guarded to avoid duplicate incidents and evidence. Eligible new anomalies can be attached to existing active incidents. Correlation preserves existing incident lifecycle status and does not silently reopen resolved or closed incidents.

### Dependency context

A dependency edge is directed:

`source_service_id -> target_service_id`

The source is the caller/dependent service; the target is the called dependency.

Example:

`checkout-api -> orders-database`

A dependency edge describes topology, not proof that the target caused a failure.

### Root-cause investigation

The ranker groups incident evidence and relevant contextual anomaly observations by service. It computes normalized factors and combines them with explicit weights:

```text
score =
    0.25 * temporal
  + 0.35 * dependency
  + 0.25 * severity
  + 0.15 * coverage
```

The result is a deterministic heuristic score, not a probability or calibrated measure of causal likelihood.

The current implementation considers direct dependency neighbors rather than performing unrestricted multi-hop causal analysis.

### Evidence and explanation

- `ANOMALY`: original anomaly evidence attached to the incident.
- `ANOMALY_CONTEXT`: nearby observations added to provide context during investigation.

The timeline and investigation summary expose recorded facts and ranking explanations. Context evidence must not be mislabeled as original incident evidence.

The investigation interface presents candidate services, ranking factors, evidence, and explanatory details so that users can inspect why a service was ranked.

## 9. Incident lifecycle

Lifecycle operations are distinct from root-cause analysis.

The supported operations include:

- `POST /incidents/{id}/acknowledge`
- `POST /incidents/{id}/lifecycle/investigate`
- `POST /incidents/{id}/resolve`
- `POST /incidents/{id}/reopen`
- `POST /incidents/{id}/close`

Each valid lifecycle transition creates an `IncidentEvent` audit record.

The root-cause investigation operation remains:

`POST /incidents/{id}/investigate`

The separate lifecycle investigation route prevents conflicts between changing incident status and running root-cause analysis.

## 10. Current implementation boundaries

The current system provides:

- A React-based monitoring dashboard.
- API-key-based backend authentication.
- Tenant- and environment-aware resource access.
- Log, metric, and trace ingestion and querying.
- Statistical anomaly detection.
- Incident correlation and lifecycle management.
- Service dependency management.
- Deterministic root-cause ranking.
- Investigation timelines, summaries, and audit history.

Advanced machine-learning models, deep-learning-based anomaly detection, LLM-powered investigation, background processing infrastructure, and production cloud deployment are future development areas. They should be introduced incrementally and validated against actual system requirements.

## 11. Deliberate non-goals for the current MVP

Kafka, Kubernetes, microservices, distributed queues, and a complex event bus are not required for the current MVP.

Revisit them only when ingestion volume, throughput, reliability objectives, or deployment constraints demonstrate a clear need.

The priority is to maintain a reliable, explainable, and testable foundation before introducing additional infrastructure complexity.