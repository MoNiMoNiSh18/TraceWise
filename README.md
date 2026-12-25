# TraceWise

**Understand failures. Find the cause. Restore reliability.**

TraceWise is an early-stage cloud reliability and root-cause intelligence platform. It brings application logs, metrics, traces, service relationships, anomaly detection, incident management, and explainable root-cause ranking into one investigation workflow.

> **Current status (25 December 2026):** The backend foundation and core reliability-investigation workflows are implemented. The latest user-reported full test run passed **81 tests**, and the changes were pushed to GitHub. The frontend, LLM-based investigation, cloud deployment, and production operations are not yet implemented.

## Contents

- [Product workflow](#product-workflow)
- [What is implemented](#what-is-implemented)
- [Architecture](#architecture)
- [Technology](#technology)
- [Repository layout](#repository-layout)
- [Local setup](#local-setup)
- [API overview](#api-overview)
- [Important engineering concepts](#important-engineering-concepts)
- [Tests](#tests)
- [Known limitations and next steps](#known-limitations-and-next-steps)
- [Security](#security)

## Product workflow

The backend currently supports this workflow:

1. An application sends logs, metrics, and distributed trace spans to TraceWise.
2. API-key authentication and scope checks authorize the request.
3. The service and environment are resolved from the authenticated key; the client cannot choose another tenant.
4. Telemetry is validated and stored in PostgreSQL.
5. Developers can query stored telemetry.
6. A statistical detector compares recent metric values with a historical baseline and creates anomaly records.
7. Related open anomalies can be correlated into incidents.
8. A service dependency graph provides topology context.
9. An investigation ranks plausible root-cause services using explicit heuristic factors.
10. The incident summary, evidence timeline, root-cause candidates, and lifecycle history can be queried.

This produces **ranked hypotheses supported by recorded evidence**, not proof of causation.

## What is implemented

### Platform and security foundation

- FastAPI application with `/api/v1` routes.
- PostgreSQL persistence through SQLAlchemy and Psycopg.
- Alembic schema migrations.
- Organization, user, membership, environment, service, and API-key models.
- API keys stored as SHA-256 hashes with lookup prefixes, scopes, expiry, and revocation support.
- Organization and environment authorization checks.
- Tenant-aware composite foreign keys for important relationships.

### Telemetry

- Batch ingestion for logs, metrics, and traces.
- Timezone-aware timestamps and strict request schemas.
- Maximum batch size of 500 records.
- Bounded JSON metadata validation.
- Transaction rollback on failed writes.
- Duplicate trace spans return HTTP `409 Conflict`; the complete trace batch is rolled back.
- Logs and metrics are append-only.
- Read endpoints support service/time filters and pagination.

### Anomaly detection

- Statistical metric-series detector using baseline mean and population standard deviation.
- Metric series are separated by metric name and labels.
- Z-score severity thresholds:

  | Absolute Z-score | Severity |
  |---:|---|
  | 2 or higher | LOW |
  | 3 or higher | MEDIUM |
  | 4 or higher | HIGH |
  | 6 or higher | CRITICAL |

- Existing anomaly checks help avoid duplicate detections when detection is rerun.
- A changed observation against a zero-variance baseline is treated as a critical deviation.
- The detector is a deterministic MVP heuristic, not a trained predictive model.

### Incidents and investigation

- Correlate open anomalies for a service within a configurable lookback and correlation window.
- Prevent duplicate incident creation and duplicate anomaly evidence.
- Attach newly eligible anomalies to existing active incidents.
- Preserve resolved/closed incident states rather than silently reopening them.
- Escalate incident severity while preserving its lifecycle status.
- Environment-aware service dependency create/list/delete endpoints.
- Root-cause ranking based on temporal precedence, dependency relevance, severity, and evidence coverage.
- Original `ANOMALY` evidence is distinct from contextual `ANOMALY_CONTEXT` evidence.
- Investigation reruns reuse contextual evidence and replace candidate rankings.
- Incident summary and timeline endpoints.
- Incident lifecycle transitions with an audit-event history.

## Architecture

TraceWise is currently a **modular monolith**. HTTP routing, validation, domain logic, and persistence are separated into API, schema, service, and model layers. A separate distributed architecture is not justified for this MVP yet.

```text
Instrumented services
    | logs / metrics / traces
    v
FastAPI API (/api/v1)
    |
    +-- API-key authentication and scope authorization
    +-- Pydantic request validation
    +-- organization / environment / service authorization
    v
Application services
    |
    +-- Telemetry ingestion and query
    +-- Statistical anomaly detection
    +-- Incident correlation and lifecycle
    +-- Service dependency management
    +-- Evidence timeline, summary, root-cause ranking
    v
PostgreSQL
    |
    +-- Identity and tenant resources
    +-- Logs, metrics, traces
    +-- Anomalies, incidents, evidence
    +-- Dependency edges, root-cause candidates, incident events
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for component responsibilities and data flow.

## Technology

| Area | Technology | Status |
|---|---|---|
| API | Python, FastAPI | Implemented |
| Validation | Pydantic v2 | Implemented |
| ORM | SQLAlchemy | Implemented |
| Migrations | Alembic | Implemented |
| Database | PostgreSQL 17 | Implemented locally |
| Driver | Psycopg 3 | Implemented |
| Local database runtime | Docker Compose | Implemented |
| Authentication | Scoped API keys, SHA-256 hashes | Implemented |
| Tests | pytest, FastAPI TestClient, PostgreSQL integration tests | Implemented |
| Frontend | React, TypeScript, Tailwind CSS | Planned |
| Charts | Recharts (candidate) | Planned |
| Advanced anomaly ML | Evaluation-led statistical/ML methods | Planned |
| LLM investigation | Evidence-grounded GenAI layer | Planned |
| Cloud/CI/CD | Cloud hosting and CI pipeline | Planned |

## Repository layout

```text
TraceWise/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # HTTP endpoints
│   │   ├── core/            # Settings and API-key security
│   │   ├── database/        # SQLAlchemy base and sessions
│   │   ├── models/          # ORM entities and constraints
│   │   ├── schemas/         # Pydantic request/response contracts
│   │   ├── services/        # Business logic
│   │   └── main.py          # FastAPI app and router registration
│   ├── migrations/          # Alembic migration history
│   ├── scripts/             # Local seed and maintenance scripts
│   ├── tests/               # Unit and integration tests
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
├── docs/
│   ├── ARCHITECTURE.md
│   ├── BACKEND_GUIDE.md
│   ├── DATABASE.md
│   ├── LEARNING_NOTES.md
│   ├── PRD.md
│   ├── ROOT_CAUSE_RANKING.md
│   └── SERVICE_DEPENDENCIES.md
├── docker-compose.yml
├── .env.example
└── README.md
```

## Local setup

The commands below use Windows Command Prompt (CMD). Run commands from the indicated directory.

### Prerequisites

- Git
- Docker Desktop with Docker Compose
- Python compatible with the pinned dependencies
- A terminal

### 1. Clone and configure PostgreSQL

```cmd
git clone https://github.com/MoNiMoNiSh18/TraceWise.git
cd TraceWise
copy .env.example .env
```

Edit the root `.env` with local-only values:

```env
POSTGRES_DB=tracewise_db
POSTGRES_USER=tracewise_user
POSTGRES_PASSWORD=replace_with_a_local_password
```

Start the database:

```cmd
docker compose up -d postgres
docker compose ps
```

The Compose file maps host port `5433` to container port `5432`. Wait until PostgreSQL reports healthy.

### 2. Create the backend environment

```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create `backend/.env` using the same credentials as the root `.env`:

```env
DATABASE_URL=postgresql+psycopg://tracewise_user:replace_with_a_local_password@127.0.0.1:5433/tracewise_db
```

Do not commit either `.env` file.

### 3. Apply migrations

From `TraceWise\backend` with `.venv` active:

```cmd
alembic upgrade head
```

### 4. Seed development data

```cmd
python -m scripts.seed_dev_data
```

The development seed script creates local organization/environment/service data and generates an API key. The raw key is displayed once. Store it securely; do not paste it into source files, commits, screenshots, or chat.

Optional demo data scripts include:

```cmd
python -m scripts.seed_anomaly_demo
python -m scripts.seed_multiservice_demo
```

Read each script before running it again against an existing database. These scripts create synthetic development data, not production telemetry or model-evaluation datasets.

### 5. Run the API

From `TraceWise\backend`:

```cmd
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API root: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/api/v1/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

Use Swagger's **Authorize** control or send the `X-API-Key` header when calling protected endpoints.

## API overview

All endpoints are under `/api/v1`. The exact request/response models are visible in Swagger at `/docs`.

| Method | Endpoint | Scope | Purpose |
|---|---|---|---|
| GET | `/health` | Public | Health check |
| POST | `/ingest/logs` | `logs:write` | Batch log ingestion |
| POST | `/ingest/metrics` | `metrics:write` | Batch metric ingestion |
| POST | `/ingest/traces` | `traces:write` | Batch trace-span ingestion |
| GET | `/telemetry/logs` | `logs:read` | Query logs |
| GET | `/telemetry/metrics` | `metrics:read` | Query metrics |
| GET | `/telemetry/traces` | `traces:read` | Query traces |
| POST | `/anomalies/detect` | `anomalies:write` | Run metric anomaly detection |
| GET | `/anomalies` | `anomalies:read` | List anomalies |
| POST | `/incidents/correlate` | `incidents:write` | Correlate anomalies into incidents |
| GET | `/incidents` | `incidents:read` | List incidents |
| POST | `/incidents/{id}/acknowledge` | `incidents:write` | Acknowledge an incident |
| POST | `/incidents/{id}/lifecycle/investigate` | `incidents:write` | Change lifecycle status to investigating |
| POST | `/incidents/{id}/resolve` | `incidents:write` | Resolve an incident |
| POST | `/incidents/{id}/reopen` | `incidents:write` | Reopen a resolved incident |
| POST | `/incidents/{id}/close` | `incidents:write` | Close a resolved incident |
| GET | `/incidents/{id}/history` | `incidents:read` | Read lifecycle audit events |
| GET | `/dependencies` | `dependencies:read` | List service dependencies |
| POST | `/dependencies` | `dependencies:write` | Create a dependency |
| DELETE | `/dependencies/{id}` | `dependencies:write` | Delete a dependency |
| POST | `/incidents/{id}/investigate` | `incidents:write` | Run root-cause investigation |
| GET | `/incidents/{id}/root-causes` | `incidents:read` | Read ranked candidates |
| GET | `/incidents/{id}/timeline` | `incidents:read` | Read investigation timeline |
| GET | `/incidents/{id}/summary` | `incidents:read` | Read investigation summary |

**Important route distinction:** `/incidents/{id}/investigate` runs root-cause analysis. `/incidents/{id}/lifecycle/investigate` changes the incident's lifecycle status. They are different operations.

### Telemetry ingestion contract

- A batch contains a `service_id` and between 1 and 500 records.
- Timestamps must include a timezone.
- Metric values must be finite numbers.
- Trace IDs and span IDs must match the required hexadecimal lengths.
- Trace end time cannot precede start time.
- Metadata is JSON data with bounded size and nesting.
- Service ownership is derived from the API key's organization/environment scope.
- Duplicate trace-span identity returns `409 Conflict` and rolls back the entire submitted trace batch.

## Important engineering concepts

### Tenant isolation

An API key identifies an organization and may optionally be restricted to one environment. Every protected query must respect those boundaries. Composite foreign keys add database-level protection, but do not replace application authorization.

### Anomaly detection

The detector groups metric points by metric name and labels. It uses historical baseline mean and population standard deviation to calculate an absolute Z-score. Thresholds are initial heuristics and have not been established as production-grade alert thresholds.

### Incident correlation

Only eligible open anomalies in the requested service and time range are considered. Correlation groups anomalies by time proximity. The implementation also handles repeated requests, newly arriving anomalies, evidence uniqueness, active incident attachment, and concurrent correlation safeguards.

### Root-cause ranking

The current deterministic weighted heuristic uses:

| Factor | Weight |
|---|---:|
| Temporal precedence | 0.25 |
| Dependency relevance | 0.35 |
| Anomaly severity | 0.25 |
| Evidence coverage | 0.15 |

The score is **not a probability** and does not establish causality. Direct dependency neighbors are considered; trace-span causal analysis is not yet part of the ranker. See [docs/ROOT_CAUSE_RANKING.md](docs/ROOT_CAUSE_RANKING.md).

### Incident lifecycle and history

Incidents can be acknowledged, moved into investigation, resolved, reopened, and closed subject to explicit transition rules. Lifecycle changes create `IncidentEvent` records with previous/new status, event type, optional description, actor API-key reference, and timestamp.

## Tests

Run from `TraceWise\backend` with the virtual environment activated:

```cmd
python -m pytest -q
```

**Latest reported result:** 81 tests passed (25 December 2026). This is the result reported after completing telemetry-ingestion hardening. Re-run the suite in your own working tree after pulling changes or modifying code.

Integration tests require a working PostgreSQL test configuration. Use a disposable test database. Never point destructive test setup at production data.

## Known limitations and next steps

The backend has a broad functional foundation, but TraceWise is not production-ready.

- No React frontend or end-user dashboard yet.
- No LLM-based investigation or RAG layer yet.
- No background worker/scheduler for continuous anomaly detection or correlation.
- No production deployment, CI/CD pipeline, or managed secrets setup yet.
- No mature rate limiting, quotas, billing, retention, partitioning, or tenant usage controls.
- Statistical thresholds and root-cause weights need evaluation against labeled, repeatable incident datasets.
- Root-cause ranking uses direct dependency context and anomaly evidence; it does not prove causality.
- Authentication currently centers on API keys for service-to-platform access; interactive user authentication and organization administration need further work.

Recommended next phase: preserve the completed backend as a stable baseline, then build the React + TypeScript frontend and integrate it with the existing API contracts. Avoid adding infrastructure such as Kafka or Kubernetes until measured requirements justify it.

## Security

- Never commit `.env`, raw API keys, passwords, or production credentials.
- Keep `.env.example` values as placeholders only.
- Do not use development seed credentials in production.
- Rotate credentials if they have been included in a shared archive, screenshot, commit, or message.
- Back up persistent database data before destructive operations.
- `docker compose down -v` removes the PostgreSQL volume and its data; do not run it unless you intentionally want to destroy that local database.
