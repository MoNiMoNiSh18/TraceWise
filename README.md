# TraceWise

**Understand failures. Find the cause. Restore reliability.**

TraceWise is an early-stage cloud reliability and root-cause intelligence platform. It brings application logs, metrics, distributed traces, service relationships, anomaly detection, incident management, and explainable root-cause ranking into one investigation workflow.

**Current status:** TraceWise includes an integrated FastAPI backend and React + TypeScript dashboard, PostgreSQL persistence, telemetry ingestion, statistical anomaly detection, incident correlation, dependency-aware root-cause ranking, and investigation workflows. The backend test suite has 89 passing tests. The root-cause ranking engine was evaluated across 20 synthetic scenarios, achieving 45% Top-1 accuracy, 100% Top-3 accuracy, and 0.7083 MRR. Advanced ML models and LLM-based investigation remain planned enhancements.

## Screenshots

TraceWise provides a unified dashboard for monitoring services, exploring telemetry, reviewing anomalies, and investigating incidents.

### Overview Dashboard
![TraceWise Overview](docs/screenshots/overview.png)

### Telemetry Dashboard
![Telemetry Dashboard](docs/screenshots/telemetry.png)

### Anomaly Detection
![Anomalies](docs/screenshots/anomalies.png)

### Incident Management
![Incidents](docs/screenshots/incidents.png)

### Root-Cause Investigation
![Root-Cause Investigation](docs/screenshots/investigation.png)

### Service Dependencies
![Service Dependencies](docs/screenshots/dependencies.png)

## Contents

- [Product workflow](#product-workflow)
- [Implemented functionality](#implemented-functionality)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository layout](#repository-layout)
- [Local setup](#local-setup)
- [API overview](#api-overview)
- [Important engineering concepts](#important-engineering-concepts)
- [Testing](#testing)
- [Current limitations and roadmap](#current-limitations-and-roadmap)
- [Security](#security)

## Product workflow

TraceWise supports the following reliability investigation workflow:

1. Applications send logs, metrics, and distributed trace spans to TraceWise.
2. API-key authentication and scope checks authorize requests.
3. The authenticated organization and environment determine resource access.
4. Telemetry is validated and stored in PostgreSQL.
5. Developers query telemetry through service and time filters.
6. Statistical detection identifies unusual metric observations.
7. Related anomalies can be correlated into incidents.
8. Service dependency relationships provide topology context.
9. Root-cause investigation ranks plausible services using explainable heuristic factors.
10. Developers inspect incident evidence, timelines, candidate explanations, and lifecycle history through the dashboard.

TraceWise produces **ranked hypotheses supported by recorded evidence**, not proof of causation.

## Implemented functionality

### Backend platform and security

- FastAPI application with versioned `/api/v1` routes.
- PostgreSQL persistence using SQLAlchemy and Psycopg.
- Alembic database migrations.
- Organization, environment, service, and API-key resource foundations.
- Scoped API-key authentication and authorization.
- API-key hashes, lookup prefixes, expiry, and revocation support.
- Organization and environment isolation.
- Tenant-aware database relationships and constraints.

### Telemetry ingestion and querying

- Batch ingestion for logs, metrics, and distributed trace spans.
- Timezone-aware timestamp validation.
- Maximum batch size of 500 records.
- Bounded JSON metadata validation.
- Transaction rollback for failed writes.
- Duplicate trace-span detection with HTTP `409 Conflict` and batch rollback.
- Append-only logs and metrics.
- Read endpoints with service filters, time filters, and pagination.

### Anomaly detection

- Statistical metric-series detection using baseline mean and population standard deviation.
- Metric grouping by metric name and labels.
- Z-score-based severity classification:
  - 2 or higher: LOW
  - 3 or higher: MEDIUM
  - 4 or higher: HIGH
  - 6 or higher: CRITICAL
- Duplicate-detection safeguards when detection is rerun.
- Special handling for deviations against zero-variance baselines.

The current detector is a deterministic statistical approach, not a trained predictive model.

### Incident management and investigation

- Correlation of eligible open anomalies within configurable time windows.
- Duplicate incident and evidence prevention.
- Attachment of newly eligible anomalies to active incidents.
- Incident severity escalation without silently changing lifecycle status.
- Explicit lifecycle transitions: acknowledge, investigate, resolve, reopen, and close.
- Lifecycle audit history through incident events.
- Environment-aware service dependency management.
- Root-cause candidate ranking using temporal precedence, dependency relevance, severity, and evidence coverage.
- Distinction between direct anomaly evidence and contextual anomaly evidence.
- Investigation summary and timeline endpoints.

### Frontend dashboard

The React + TypeScript frontend connects to the authenticated backend API.

Implemented pages:

- **Overview:** workspace metrics, registered services, telemetry activity, anomalies, and incidents.
- **Services:** registered service information.
- **Telemetry:** logs, metrics, traces, time-range selection, service selection, and activity visualization.
- **Anomalies:** anomaly observations with severity, service, and status filters, plus sorting by time and score.
- **Incidents:** incident listing and lifecycle management.
- **Dependencies:** service relationship overview and dependency creation/deletion.
- **Incident investigation:** root-cause candidates, supporting evidence, expandable timeline details, service dependencies, and lifecycle audit history.

The frontend keeps the API key in application memory rather than persistent browser storage.

## Architecture

TraceWise currently follows a **modular monolith** architecture. API routing, validation, business logic, and database persistence are separated into dedicated layers.

```text
Applications and services
        |
        | Logs / Metrics / Traces
        v
React + TypeScript Dashboard
        |
        v
FastAPI API (/api/v1)
        |
        +-- API-key authentication and scope authorization
        +-- Pydantic request validation
        +-- Organization / environment / service authorization
        |
        v
Application services
        |
        +-- Telemetry ingestion and querying
        +-- Statistical anomaly detection
        +-- Incident correlation and lifecycle
        +-- Service dependency management
        +-- Evidence timeline and investigation
        +-- Explainable root-cause ranking
        |
        v
PostgreSQL
        |
        +-- Organizations and environments
        +-- Services and API keys
        +-- Logs, metrics, and traces
        +-- Anomalies and incidents
        +-- Evidence and dependency relationships
        +-- Root-cause candidates and incident events
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for more detail.

## Technology stack

| Area | Technology | Status |
|---|---|---|
| Backend language | Python | Implemented |
| API framework | FastAPI | Implemented |
| Validation | Pydantic v2 | Implemented |
| ORM | SQLAlchemy | Implemented |
| Migrations | Alembic | Implemented |
| Database | PostgreSQL 17 | Implemented locally |
| Database driver | Psycopg 3 | Implemented |
| Local database runtime | Docker Compose | Implemented |
| Authentication | Scoped API keys | Implemented |
| Backend tests | pytest | Implemented |
| Frontend | React + TypeScript + Vite | Implemented |
| Styling | Tailwind CSS v4 | Implemented |
| Routing | React Router | Implemented |
| HTTP client | Axios | Implemented |
| Charts | Recharts | Implemented |
| Icons | Lucide React | Implemented |
| Advanced anomaly ML | Statistical/ML evaluation | Planned |
| GenAI investigation | Evidence-grounded LLM/RAG | Planned |
| Deployment | Cloud hosting and CI/CD | Planned |

## Repository layout

```text
TraceWise/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Versioned API endpoints
│   │   ├── core/            # Configuration and security
│   │   ├── database/        # Database setup and sessions
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # Business logic
│   │   └── main.py          # FastAPI application
│   ├── migrations/          # Alembic migrations
│   ├── scripts/             # Development scripts
│   ├── tests/               # Backend tests
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Dashboard and feature components
│   │   ├── lib/             # API client and types
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
├── docs/
│   ├── ARCHITECTURE.md
│   ├── BACKEND_GUIDE.md
│   ├── DATABASE.md
│   ├── LEARNING_NOTES.md
│   ├── PRD.md
│   ├── ROOT_CAUSE_RANKING.md
│   └── SERVICE_DEPENDENCIES.md
├── infrastructure/
├── scripts/
├── docker-compose.yml
├── .env.example
└── README.md
```

## Local setup

The commands below use Windows Command Prompt (CMD).

### Prerequisites

- Git
- Docker Desktop with Docker Compose
- Python compatible with the backend dependencies
- Node.js and npm

### 1. Clone the repository

```cmd
git clone https://github.com/MoNiMoNiSh18/TraceWise.git
cd TraceWise
```

### 2. Configure the database

Copy the example environment file:

```cmd
copy .env.example .env
```

Configure local PostgreSQL values in the root `.env` file.

Start PostgreSQL:

```cmd
docker compose up -d postgres
docker compose ps
```

Wait for the database container to become healthy.

Check the port mapping in `docker-compose.yml` and ensure the backend database URL uses the corresponding host port.

### 3. Set up the backend

```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Configure `backend/.env` with the appropriate local `DATABASE_URL` and settings required by the application.

Apply migrations:

```cmd
alembic upgrade head
```

### 4. Start the backend API

From the `backend` directory:

```cmd
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Useful URLs:

- API health: `http://localhost:8000/api/v1/health`
- Swagger documentation: `http://localhost:8000/docs`
- OpenAPI schema: `http://localhost:8000/openapi.json`

Use the development seed scripts when a local development workspace and demo data are needed. Review a seed script before running it against an existing database.

### 5. Set up the frontend

Open a second CMD terminal:

```cmd
cd /d C:\Users\HP\Desktop\Projects\TraceWise\frontend
npm install
```

Configure `frontend/.env.local`:

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

Start the frontend:

```cmd
npm run dev
```

Open the Vite URL shown in the terminal, normally:

`http://localhost:5173`

Authenticate using a development API key with the required read and write scopes.

## API overview

All backend routes are under `/api/v1`. Consult Swagger at `/docs` for exact request and response schemas.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/ingest/logs` | Ingest logs |
| POST | `/ingest/metrics` | Ingest metrics |
| POST | `/ingest/traces` | Ingest trace spans |
| GET | `/telemetry/logs` | Query logs |
| GET | `/telemetry/metrics` | Query metrics |
| GET | `/telemetry/traces` | Query traces |
| GET | `/services` | List services |
| POST | `/anomalies/detect` | Run anomaly detection |
| GET | `/anomalies` | List anomalies |
| POST | `/incidents/correlate` | Correlate anomalies |
| GET | `/incidents` | List incidents |
| POST | `/incidents/{id}/acknowledge` | Acknowledge incident |
| POST | `/incidents/{id}/lifecycle/investigate` | Change lifecycle status |
| POST | `/incidents/{id}/resolve` | Resolve incident |
| POST | `/incidents/{id}/reopen` | Reopen incident |
| POST | `/incidents/{id}/close` | Close incident |
| GET | `/incidents/{id}/history` | Read lifecycle history |
| POST | `/dependencies` | Create dependency |
| GET | `/dependencies` | List dependencies |
| DELETE | `/dependencies/{id}` | Delete dependency |
| POST | `/incidents/{id}/investigate` | Run root-cause investigation |
| GET | `/incidents/{id}/root-causes` | Read ranked candidates |
| GET | `/incidents/{id}/timeline` | Read investigation timeline |
| GET | `/incidents/{id}/summary` | Read investigation summary |

**Important route distinction:** `/incidents/{id}/investigate` runs root-cause analysis. `/incidents/{id}/lifecycle/investigate` changes the incident lifecycle status. These are separate operations.

Protected routes require an API key and the appropriate scope.

## Important engineering concepts

### Tenant isolation

An API key identifies an organization and may be restricted to a specific environment. Protected queries must enforce these boundaries. Database constraints provide additional protection but do not replace application-level authorization.

### Anomaly detection

The detector groups metric points by metric name and labels. It compares recent observations against a historical baseline using the absolute Z-score.

The thresholds are initial heuristics and require evaluation against representative datasets before being used as production alert thresholds.

### Incident correlation

Eligible open anomalies are grouped by service and time proximity. Correlation safeguards address repeated requests, duplicate evidence, active incident attachment, severity escalation, and concurrent execution.

### Root-cause ranking

The current deterministic weighted heuristic uses four factors:

| Factor | Weight |
|---|---:|
| Temporal precedence | 0.25 |
| Dependency relevance | 0.35 |
| Anomaly severity | 0.25 |
| Evidence coverage | 0.15 |

The resulting score is **not a probability** and does not establish causality. The current implementation uses direct dependency context and recorded anomaly evidence; it does not yet perform full distributed-trace causal analysis.

See [docs/ROOT_CAUSE_RANKING.md](docs/ROOT_CAUSE_RANKING.md).

### Root-Cause Ranking Evaluation

The deterministic root-cause ranking engine was evaluated using **20 synthetic incident scenarios** covering five scenario types:

- Upstream dependency
- Downstream dependent
- Direct root evidence
- Multiple impacted services
- Competing dependencies

The evaluation measures whether the known root-cause service appears near the top of the ranked candidate list.

| Metric | Result |
|---|---:|
| Total scenarios | 20 |
| Top-1 accuracy | 45% (9/20) |
| Top-3 accuracy | 100% (20/20) |
| Mean Reciprocal Rank (MRR) | 0.7083 |

**Metric definitions:**
- **Top-1 accuracy:** Percentage of scenarios where the correct root-cause service is ranked first.
- **Top-3 accuracy:** Percentage of scenarios where the correct service appears within the first three candidates.
- **MRR:** Measures how highly the correct candidate is ranked, rewarding higher positions.

The evaluation also helped identify and correct a dependency-relevance scoring issue affecting services that were both incident-impacted and called dependencies.

These results are from a controlled synthetic evaluation, not a production incident dataset. They should not be interpreted as real-world root-cause prediction accuracy.

Evaluation reports are generated at:

- `backend/reports/root_cause_evaluation.json`
- `backend/reports/root_cause_evaluation.csv`

To reproduce the evaluation, run from the backend directory:

```cmd
python scripts\evaluate_root_cause_ranking.py
```

### Incident lifecycle and audit history

Incident lifecycle transitions are explicit and recorded as audit events. History includes event type, previous and new status, description, actor reference when available, and timestamp.

## Testing

### Backend

Run from the `backend` directory with the virtual environment activated:

```cmd
python -m pytest -q
```

The latest full backend test result reported during development was **89 passing tests**. Re-run the suite after pulling changes or modifying code.

### Frontend

Run from the `frontend` directory:

```cmd
npm run build
```

The production build has completed successfully during frontend integration.

## Current limitations and roadmap

TraceWise has a working local application foundation, but it is not yet production-ready.

### Implemented

- Backend API and PostgreSQL persistence.
- Tenant-aware API-key authentication.
- Telemetry ingestion and querying.
- Statistical anomaly detection.
- Incident correlation and lifecycle management.
- Service dependency management.
- Explainable root-cause ranking.
- React dashboard integrated with the backend.
- Investigation evidence, timelines, and audit history.

### Future work

- Evaluate and introduce advanced anomaly-detection models where they demonstrate measurable value.
- Add evidence-grounded LLM investigation and retrieval-augmented generation.
- Improve distributed-trace and service-topology reasoning.
- Add automated background processing and scheduled detection.
- Complete cloud deployment and CI/CD.
- Introduce production-grade rate limits, quotas, retention policies, monitoring, and operational controls.
- Evaluate root-cause ranking against labeled incident datasets.
- Complete interactive user authentication and organization administration.

The project will prioritize a reliable, testable MVP before introducing distributed infrastructure such as Kafka or Kubernetes.

## Security

- Never commit `.env`, API keys, passwords, or production credentials.
- Keep `.env.example` values as placeholders.
- Do not use development credentials in production.
- Rotate credentials if they are exposed in a commit, screenshot, archive, or message.
- Back up persistent database data before destructive operations.
- Be careful with `docker compose down -v`: it removes Compose-managed volumes and can delete local PostgreSQL data.
