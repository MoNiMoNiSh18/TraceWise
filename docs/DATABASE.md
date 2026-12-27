# TraceWise Database Design

## 1. Database technology

TraceWise uses:

- PostgreSQL 17
- SQLAlchemy 2.x for ORM and database operations
- Alembic for schema migrations
- Psycopg as the PostgreSQL driver

The database stores tenant resources, telemetry, reliability intelligence, service dependencies, and incident lifecycle history.

The schema is designed for a modular-monolith MVP while maintaining clear organization and environment boundaries.

## 2. Design conventions

The database follows these conventions:

- UUID primary keys for application entities.
- Timezone-aware timestamps.
- UTC timestamps for persisted event times.
- Organization-scoped tenant data.
- JSON columns for flexible attributes, labels, and evidence details where appropriate.
- Foreign keys and composite foreign keys for tenant-aware references.
- Indexes for common organization, service, incident, and time-based queries.
- Alembic migrations for controlled schema evolution.

Database constraints provide structural integrity. Application-level authorization is still required for every tenant-sensitive query.

## 3. Identity and tenancy

| Table | Purpose |
|---|---|
| `organizations` | Tenant accounts |
| `users` | User accounts |
| `memberships` | User-to-organization roles |

An organization is the primary tenant boundary.

Resources belonging to one organization must not be accessible through another organization's API key.

## 4. Cloud resources

| Table | Purpose |
|---|---|
| `environments` | Development, staging, production, and other isolated environments |
| `services` | Applications and infrastructure services |
| `api_keys` | Hashed API credentials with organization, optional environment, scopes, expiry, and revocation information |

API keys are stored as hashes rather than raw credentials. The raw key is provided to the client when issued and must not be persisted or exposed in application logs.

An API key can be organization-scoped or restricted to a particular environment.

This distinction is enforced by application authorization and reinforced by database relationships.

## 5. Telemetry

| Table | Purpose |
|---|---|
| `logs` | Structured application log events |
| `metrics` | Numeric time-series measurements |
| `traces` | Distributed tracing spans |
| `service_dependencies` | Directed relationships between services |

### Logs

Logs represent timestamped application events. They contain fields such as service identity, severity, message, recorded time, and structured attributes.

### Metrics

Metrics represent numeric measurements over time. A metric point includes a metric name, value, recorded time, optional unit, and labels.

These records are used by the anomaly detection workflow.

### Traces

Trace records represent individual spans within distributed traces. Span identity includes organization, service, trace ID, and span ID.

Duplicate trace-span identities are rejected. A duplicate within a submitted trace batch results in HTTP 409 and rolls back the batch.

### Service dependencies

Dependencies represent service topology.

A directed relationship:

`source_service_id -> target_service_id`

means the source service calls the target service.

Dependency records are environment-aware and must reference valid services within the appropriate tenant and environment.

## 6. Reliability intelligence

| Table | Purpose |
|---|---|
| `anomalies` | Detected unusual metric behavior |
| `incidents` | Grouped reliability events |
| `evidence` | Supporting observations attached to incidents |
| `root_cause_candidates` | Ranked possible causes |

### Anomalies

An anomaly represents an unusual observation detected by the statistical detection workflow.

It retains the relevant service, metric context, observed values, detection time, severity, and lifecycle information.

Anomaly records are used by incident correlation and investigation.

### Incidents

An incident groups related anomalies into a reliability event.

Incident records contain information such as organization, environment, affected service, title, description, severity, status, creation time, and lifecycle timestamps.

Correlation can attach additional eligible anomalies to an existing active incident without creating duplicate evidence.

### Evidence

Evidence records connect observations to incidents.

Two important evidence types are:

- `ANOMALY`: original anomaly evidence attached to an incident.
- `ANOMALY_CONTEXT`: nearby observations included to provide additional investigation context.

These types must remain distinct. Contextual observations should not be presented as though they originally triggered the incident.

### Root-cause candidates

Root-cause candidate records represent services ranked by the investigation workflow.

They retain the candidate's ranking information and supporting explanation so the investigation interface can present the results.

The ranking score is a deterministic heuristic, not a calibrated probability.

## 7. Incident lifecycle and audit history

| Table | Purpose |
|---|---|
| `incidents` | Current incident state and lifecycle timestamps |
| `incident_events` | Historical lifecycle transitions and event descriptions |

The `incidents` table stores the current state of an incident.

The `incident_events` table records valid lifecycle transitions, including information such as:

- Incident reference.
- Organization and environment.
- Event type.
- Previous status.
- New status.
- Description.
- Optional actor API key reference.
- Event creation timestamp.

This allows the application to display incident history separately from the current incident status.

Root-cause investigation is a separate operation and should not be confused with lifecycle transitions.

## 8. Tenant isolation and relational integrity

Tenant-owned records carry an organization ID.

Composite foreign keys protect references between tenant-owned resources, including:

- Services and environments.
- API keys and environments.
- Telemetry and services/environments.
- Dependencies and services.
- Incidents and environments.
- Evidence and incidents.
- Root-cause candidates and incidents/services.
- Incident events and incidents.

The exact constraints depend on the individual model relationships and migrations.

Application queries must still filter by the authenticated organization and permitted environment.

Database constraints complement, but do not replace, authorization checks.

## 9. Indexing and query considerations

TraceWise frequently queries data by organization, service, incident, and timestamp.

Indexes should support the access patterns used by:

- Telemetry ingestion and time-range queries.
- Service-specific anomaly detection.
- Incident correlation.
- Incident evidence retrieval.
- Investigation timelines.
- Incident lifecycle history.
- Dependency lookup.

Index changes should be introduced through migrations and validated against actual query patterns.

Avoid adding indexes without considering their storage and write-performance costs.

## 10. Transaction and consistency rules

Database transactions are important for keeping related operations consistent.

Examples:

- A telemetry batch is committed as a unit.
- A failed ingestion batch is rolled back.
- A duplicate trace span causes the affected trace batch to roll back.
- Incident correlation protects against duplicate incident creation and duplicate evidence.
- Lifecycle transitions update incident state and append the corresponding audit event.

When a workflow changes multiple related records, verify that those changes are committed or rolled back consistently.

## 11. Migration management

Alembic manages database schema evolution.

Important locations:

- `backend/app/models/`
- `backend/app/database/`
- `backend/migrations/env.py`
- `backend/migrations/versions/`

A typical schema-change workflow is:

1. Update the relevant SQLAlchemy model.
2. Generate or write an Alembic migration.
3. Inspect the generated migration carefully.
4. Apply the migration to the development database.
5. Verify the resulting schema.
6. Run the relevant tests.

Do not casually modify migrations that have already been applied to a shared database. Prefer a new migration for subsequent schema changes.

## 12. Current MVP boundaries

The current schema supports:

- Organizations and tenant resources.
- Environment-aware services and API keys.
- Logs, metrics, and traces.
- Service dependency relationships.
- Statistical anomalies.
- Correlated incidents.
- Incident evidence and root-cause candidates.
- Incident lifecycle and audit history.

Potential future database improvements include:

- Telemetry retention policies and partitioning.
- Metric aggregation and rollups.
- Alert policies and notification history.
- Organization-level usage and billing.
- More detailed trace relationship modeling.
- Storage and indexing optimizations for higher ingestion volumes.

These are future extensions, not assumptions about the current schema.