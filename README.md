# TraceWise

**Understand failures. Find the cause. Restore reliability.**

TraceWise is an early-stage cloud reliability and root-cause intelligence platform. Its goal is to help developers investigate application reliability issues by bringing together logs, metrics, traces, anomaly detection, service relationships, and evidence-grounded investigation.

> **Project status:** Backend MVP in active development. Telemetry ingestion, telemetry querying, API-key authentication, tenant-aware data models, and initial statistical metric anomaly detection are implemented. Incident correlation, root-cause ranking, AI investigation, the frontend, and cloud deployment are planned but are not yet implemented.

---

## Table of contents

- [What TraceWise is building](#what-tracewise-is-building)
- [Current implementation](#current-implementation)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Database migrations and development data](#database-migrations-and-development-data)
- [Running the API](#running-the-api)
- [API overview](#api-overview)
- [Authentication and permissions](#authentication-and-permissions)
- [Running tests](#running-tests)
- [Current limitations](#current-limitations)
- [Development roadmap](#development-roadmap)
- [Security notes](#security-notes)

## What TraceWise is building

Modern applications generate logs, metrics, and distributed traces, but investigating an incident often requires developers to correlate information across multiple systems manually.

TraceWise aims to provide a unified workflow:

1. Collect telemetry from instrumented applications and services.
2. Store and query telemetry within an organization and environment boundary.
3. Detect unusual metric behavior against a statistical baseline.
4. Correlate related anomalies into incidents.
5. Examine service dependencies and supporting telemetry to rank possible root causes.
6. Generate investigation summaries grounded in recorded evidence.

The long-term goal is an accessible, cloud-hosted SaaS product. The current repository is focused on building and validating the backend foundation first.

## Current implementation

### Implemented

- FastAPI application with versioned API routes.
- PostgreSQL persistence using SQLAlchemy 2.x and Alembic migrations.
- Organization, user, membership, environment, service, and API-key data models.
- Tenant-aware relationships and composite foreign-key constraints for important resource relationships.
- API-key authentication with hashed key storage, expiration, revocation, and scope checks.
- Batch ingestion endpoints for logs, metrics, and traces.
- Tenant- and service-scoped telemetry query endpoints with time filters and pagination.
- Initial statistical metric anomaly detection using a baseline mean, population standard deviation, and Z-score thresholds.
- Development scripts for creating sample organization/service/API-key data and anomaly demonstration metrics.
- Automated tests for core backend behavior.

### Planned, not yet implemented

- Incident correlation and incident-management endpoints.
- Anomaly-to-incident evidence association workflow.
- Root-cause candidate generation and ranking using telemetry and service dependencies.
- LLM-based investigation and retrieval-augmented explanations.
- Background processing and scheduled detection.
- React/TypeScript frontend and interactive dashboards.
- Cloud deployment, CI/CD, usage limits, retention policies, and production operations.

The database already contains initial models for incidents, evidence, service dependencies, and root-cause candidates. Their presence does not mean the corresponding end-to-end workflows are implemented yet.

## Architecture

The current backend follows a modular-monolith structure. API routes handle HTTP concerns, schemas validate request and response data, services contain application logic, and SQLAlchemy models represent persisted data.

```text
Instrumented applications
          |
          |  Logs / Metrics / Traces
          v
      FastAPI API
          |
          +---- API-key authentication and scope checks
          +---- Request validation
          +---- Organization / environment / service authorization
          |
          v
      PostgreSQL
          |
          +---- Telemetry storage and querying
          |
          v
   Statistical anomaly detection
          |
          v
   [Planned] Incident correlation
          |
          v
   [Planned] Root-cause ranking
          |
          v
   [Planned] Evidence-grounded AI investigation
```

TraceWise is intentionally being developed as a modular monolith at this stage. Distributed infrastructure such as Kafka or Kubernetes is not required for the current MVP.

## Technology stack

| Area | Technology | Current use |
|---|---|---|
| Backend API | Python, FastAPI | Implemented |
| Validation | Pydantic | Implemented |
| ORM | SQLAlchemy 2.x | Implemented |
| Database migrations | Alembic | Implemented |
| Database | PostgreSQL | Implemented |
| Authentication | Scoped API keys, SHA-256 hashes | Implemented |
| Containerized local database | Docker Compose | Implemented |
| Testing | pytest, FastAPI TestClient | Implemented |
| Frontend | React, TypeScript, Tailwind CSS | Planned |
| Advanced ML | Additional statistical / ML methods | Planned |
| Generative AI | Hosted LLM APIs and evidence-grounded investigation | Planned |
| CI/CD and cloud hosting | GitHub Actions and cloud platform | Planned |

## Repository structure

```text
TraceWise/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Versioned API endpoints
│   │   ├── core/             # Configuration and security
│   │   ├── database/         # SQLAlchemy base and sessions
│   │   ├── models/           # Database models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Application and domain logic
│   │   └── main.py           # FastAPI application
│   ├── migrations/           # Alembic migrations
│   ├── scripts/              # Development seed and utility scripts
│   ├── tests/                # Automated tests
│   ├── .env                  # Local backend configuration (not committed)
│   ├── alembic.ini
│   └── requirements.txt
├── docs/
│   └── DATABASE.md           # Database design notes
├── .env.example              # Docker Compose database variables
├── docker-compose.yml
├── .gitignore
└── README.md
```

## Getting started

### Prerequisites

Install the following tools:

- Python (3.11 or newer recommended)
- Git
- Docker Desktop with Docker Compose
- A terminal on Windows, macOS, or Linux

The commands below use **Windows Command Prompt (CMD)** syntax.

### 1. Clone the repository

```cmd
git clone https://github.com/MoNiMoNiSh18/TraceWise.git
cd TraceWise
```

### 2. Configure the PostgreSQL container

Create the root `.env` file from the example:

```cmd
copy .env.example .env
```

Edit `.env` and set a local development password:

```env
POSTGRES_DB=tracewise_db
POSTGRES_USER=tracewise_user
POSTGRES_PASSWORD=replace_with_a_local_password
```

Start PostgreSQL:

```cmd
docker compose up -d postgres
```

The Compose configuration exposes PostgreSQL on host port **5433** and maps it to port **5432** inside the container.

Check the container:

```cmd
docker compose ps
```

Wait until the PostgreSQL service reports that it is healthy.

### 3. Create and activate the Python virtual environment

```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
```

Install backend dependencies:

```cmd
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure the backend database connection

Create `backend/.env` with the same database credentials used in the root `.env`:

```env
DATABASE_URL=postgresql+psycopg://tracewise_user:replace_with_a_local_password@127.0.0.1:5433/tracewise_db
```

Replace the example password with the value you configured in the root `.env`.

The backend reads its database connection from `backend/.env`. Do not commit either `.env` file.

## Database migrations and development data

Run these commands from the `backend` directory with the virtual environment activated.

### Apply migrations

```cmd
alembic upgrade head
```

This creates or updates the database schema using the Alembic migration history.

### Seed development organization and service

```cmd
python -m scripts.seed_dev_data
```

The script creates the local development organization, development environment, demo service, and an API key. It prints the raw API key once. **Save that key securely when it is generated; do not paste it into source code, commit it, or share it.** The database stores the key hash rather than the raw key.

If the development records already exist, inspect the script/database state before running it again; it is intended as a development bootstrap script, not a general production seeder.

### Seed anomaly demonstration metrics (optional)

```cmd
python -m scripts.seed_anomaly_demo
```

This inserts controlled metric observations for demonstrating the current statistical anomaly detector. These are synthetic development data, not real-world monitoring data or an accuracy benchmark.

## Running the API

From the `backend` directory with the virtual environment activated:

```cmd
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API will be available at:

- Root: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/api/v1/health`
- Interactive Swagger documentation: `http://127.0.0.1:8000/docs`
- OpenAPI schema: `http://127.0.0.1:8000/openapi.json`

Use the Swagger **Authorize** control to provide the development API key when testing protected endpoints.

## API overview

All versioned endpoints use the `/api/v1` prefix.

| Method | Endpoint | Required scope | Purpose |
|---|---|---|---|
| GET | `/api/v1/health` | None | Health check |
| POST | `/api/v1/ingest/logs` | `logs:write` | Ingest a batch of log records |
| POST | `/api/v1/ingest/metrics` | `metrics:write` | Ingest a batch of metric points |
| POST | `/api/v1/ingest/traces` | `traces:write` | Ingest a batch of trace spans |
| GET | `/api/v1/telemetry/logs` | `logs:read` | Query logs for an authorized service |
| GET | `/api/v1/telemetry/metrics` | `metrics:read` | Query metrics for an authorized service |
| GET | `/api/v1/telemetry/traces` | `traces:read` | Query traces for an authorized service |
| POST | `/api/v1/anomalies/detect` | `anomalies:write` | Run statistical metric anomaly detection |
| GET | `/api/v1/anomalies` | `anomalies:read` | List anomalies for an authorized service |

Protected endpoints expect the API key in the `X-API-Key` request header. Query endpoints support pagination and relevant filters; consult `/docs` for the exact request schemas and parameters.

### Anomaly detection

The current detector compares recent metric observations with a historical baseline for the same metric series. It uses the baseline mean and population standard deviation to calculate an absolute Z-score.

Current severity thresholds:

| Absolute Z-score | Severity |
|---:|---|
| 2 or higher | LOW |
| 3 or higher | MEDIUM |
| 4 or higher | HIGH |
| 6 or higher | CRITICAL |

These thresholds are an initial heuristic. The current implementation is an MVP detector and does not yet model seasonality, workload cycles, long-term trends, or metric-specific distributions.

## Authentication and permissions

TraceWise uses API keys for service-to-platform communication.

- Keys are generated with a `tw_live_` prefix.
- Only a SHA-256 hash and a lookup prefix are stored in the database.
- Keys can have scopes, expiration timestamps, and revocation timestamps.
- Environment-scoped keys are restricted to services in their authorized environment.
- Organization and service authorization is enforced by the backend; clients do not choose the organization ID for telemetry writes.

Available scopes in the current API include:

```text
logs:write       logs:read
metrics:write    metrics:read
traces:write     traces:read
anomalies:write  anomalies:read
```

Use separate keys with the minimum required permissions where practical. Never commit raw API keys or production credentials.

## Running tests

Run tests from the `backend` directory with the virtual environment activated:

```cmd
python -m pytest
```

Some tests require a working test database configuration. Use a disposable development/test database and never point destructive test setup at production data.

## Current limitations

TraceWise is under active development and is not production-ready. Known areas requiring further engineering include:

- Incident correlation and evidence association are not yet implemented as API workflows.
- Root-cause candidate ranking and AI investigation are not yet implemented.
- The current anomaly detector is statistical and intentionally simple; it is not a trained predictive model.
- Background scheduling and asynchronous ingestion processing are not yet implemented.
- Production-grade rate limiting, quotas, retention, audit logging, and operational monitoring remain future work.
- The frontend and public cloud deployment have not yet been implemented.

## Development roadmap

The planned implementation sequence is:

1. **Backend hardening:** improve persistence behavior, database constraints and indexes, anomaly idempotency, and test coverage.
2. **Incident correlation:** group related anomalies into incidents and attach traceable evidence.
3. **Root-cause intelligence:** use telemetry and service dependency context to rank plausible causes with explanations and supporting evidence.
4. **Advanced anomaly detection:** evaluate stronger statistical and machine-learning approaches against repeatable datasets.
5. **AI investigation:** add an LLM-assisted investigation layer that uses retrieved evidence and clearly separates observations from hypotheses.
6. **Frontend:** build service, telemetry, anomaly, and incident investigation views.
7. **SaaS deployment:** add cloud hosting, CI/CD, background workers, retention, usage controls, and production operations.

## Security notes

- `.env` files, API keys, database passwords, and other secrets must never be committed.
- Use `.env.example` files only for placeholder configuration values.
- Rotate any credential that has been accidentally exposed in a shared archive, commit, screenshot, or message.
- Do not use the development seed scripts or demo credentials in a production environment.
- Back up persistent database data before destructive database operations. In particular, `docker compose down -v` removes the Compose volume and its database contents.

---

Built as an independent software engineering project.
