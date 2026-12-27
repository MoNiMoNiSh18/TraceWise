# TraceWise Learning Notes and Backend Milestones

This file is a living engineering notebook. It records what TraceWise does, how its components work, and the engineering concepts worth understanding—not just a checklist of completed code.

The project is being built incrementally: a reliable backend first, followed by frontend integration, then advanced intelligence capabilities and deployment.

## Milestone 1 — Backend foundation

**Built:** FastAPI application structure, configuration, SQLAlchemy database setup, PostgreSQL connection, Alembic migrations, and health endpoint.

**Understand:**
- What an HTTP router does.
- Why request schemas are separate from ORM models.
- How a SQLAlchemy session manages a transaction.
- Why migrations are needed after schema changes.
- How application configuration differs between development and production.

## Milestone 2 — Tenant and resource foundation

**Built:** Organizations, environments, services, API keys, and supporting identity/resource relationships.

**Understand:**
- Tenant isolation.
- Organization-wide versus environment-scoped API keys.
- Authentication versus authorization.
- Why a client must not be trusted to provide its own organization ID.
- Why composite foreign keys can enforce tenant-consistent relationships.
- How API scopes limit what a key is allowed to access.

## Milestone 3 — Telemetry ingestion

**Built:** Batch ingestion endpoints for logs, metrics, and traces.

**Understand:**
- Logs, metrics, and trace spans are different telemetry primitives.
- Timezone-aware timestamps avoid ambiguous time comparisons.
- Batch writes should be transactional.
- Append-only event data differs from mutable resource state.
- Why ingestion endpoints should validate payloads before persisting them.

## Milestone 4 — Statistical anomaly detection

**Built:** A metric-series detector using a historical baseline, mean, population standard deviation, and Z-score severity thresholds.

**Understand:**
- Baseline versus detection window.
- Why metric labels define separate series.
- Why population standard deviation is used in the current implementation.
- Why a zero-variance baseline needs explicit handling.
- How severity thresholds translate statistical deviations into operational signals.
- Why a heuristic Z-score is not a probability or a production accuracy claim.

## Milestone 5 — Incident correlation

**Built:** Time-window grouping of eligible open anomalies, incident creation, evidence association, and safeguards for repeat and concurrent requests.

**Understand:**
- Correlation window versus lookback window.
- Why groups are measured from the first anomaly rather than unlimited gap-chaining.
- Idempotency and duplicate evidence.
- Row locking and database uniqueness constraints.
- Why correlation is not causation.

## Milestone 6 — Service dependencies

**Built:** Environment-aware dependency create, list, and delete APIs, with database constraints.

**Understand:**
- Edge direction: caller/source → called dependency/target.
- Why dependency edges must be environment-aware.
- Why self-dependencies and duplicate edges are rejected.
- How service topology contributes context to an investigation.
- Why topology provides context rather than causal proof.

## Milestone 7 — Root-cause ranking

**Built:** Deterministic weighted heuristic ranking based on temporal precedence, dependency relevance, severity, and evidence coverage.

| Factor | Weight |
|---|---:|
| Temporal precedence | 0.25 |
| Dependency relevance | 0.35 |
| Severity | 0.25 |
| Evidence coverage | 0.15 |

The implementation also distinguishes direct evidence from contextual evidence. Direct evidence receives full weight, while contextual evidence receives a reduced weight.

**Understand:**
- Why normalized factors are combined with explicit weights.
- Why direct and contextual evidence are distinguished.
- How dependency relationships influence candidate ranking.
- Why simultaneous timestamps provide weak temporal ordering.
- Why the score is not a calibrated probability.
- Why ranking is a hypothesis-generation aid, not a causal engine.
- Why explanations and limitations should accompany a ranking.

## Milestone 8 — Investigation timeline and explanation

**Built:** Investigation timeline events for incident creation and anomaly evidence, contextual anomaly evidence, candidate information, and investigation explanations.

**Understand:**
- Evidence provenance.
- Original evidence (`ANOMALY`) versus contextual evidence (`ANOMALY_CONTEXT`).
- The difference between an observed event and an inferred relationship.
- How an investigation UI can communicate what is observed versus inferred.
- Why an investigation should preserve enough context to explain its conclusions.

## Milestone 9 — Incident lifecycle and audit history

**Built:** Acknowledgement, investigation status, resolve, reopen, and close transitions, with `IncidentEvent` audit records.

**Understand:**
- State machines and valid transitions.
- Why lifecycle changes should be auditable.
- Why lifecycle investigation is separate from root-cause analysis.
- Why row-level locking protects concurrent transitions.
- How audit events provide a record of changes over time.

## Milestone 10 — Correlation hardening

**Built:** Duplicate incident prevention, attachment to existing active incidents, evidence deduplication, severity escalation, and protections against silently reopening resolved or closed incidents.

**Understand:**
- Idempotent APIs.
- Concurrency and transaction boundaries.
- Severity can change while lifecycle status remains unchanged.
- Why an incident is a durable record, not just a temporary grouping.
- Why repeat requests must not create duplicate incidents or evidence.

## Milestone 11 — Telemetry ingestion reliability and hardening

**Built:** Strict telemetry payload validation, bounded metadata, a 500-record batch limit, transactional rollback behavior, and predictable duplicate trace-span conflict handling.

**Understand:**
- Why JSON metadata needs size and nesting limits.
- Why one failed trace span rolls back the entire submitted trace batch under the chosen contract.
- Why a duplicate trace span is an HTTP 409 conflict.
- Why accepted counts are returned only after successful commit.
- Why logs and metrics remain append-only.
- How validation and database constraints work together to protect data integrity.

## Milestone 12 — Service discovery API

**Built:** A paginated services endpoint with organization and environment isolation, API scope enforcement, and authorized service listing.

**Understand:**
- Why the frontend needs an API to discover available services.
- How organization-wide and environment-scoped keys affect resource visibility.
- Why authorization must be enforced in backend queries, not just in the UI.
- Why stable sorting matters when implementing pagination.
- Why pagination limits the amount of data returned by an API request.

## Milestone 13 — Telemetry query API

**Built:** Query endpoints for logs, metrics, and traces, with service filtering, time ranges, optional type-specific filters, pagination, and total record counts.

**Understand:**
- The difference between ingesting telemetry and querying stored telemetry.
- Why queries should be scoped to an authorized service.
- How time-range filters work.
- Why database-level pagination is preferable to loading every record into application memory.
- Why total counts and returned page sizes are different values.
- Why an empty result set can be valid rather than an application error.

## Milestone 14 — Frontend foundation and API integration

**Built:** React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, and Lucide React frontend foundation. Integrated the application with the FastAPI backend.

Implemented:
- Backend health connection indicator.
- API key authentication gate.
- In-memory API key handling and disconnect behavior.
- Live dashboard overview.
- Services listing.
- Telemetry dashboard with logs, metrics, traces, and time-range selection.
- Anomaly listing and filtering.
- Incident listing and investigation workspace.
- Service dependency management.
- Investigation timeline, root-cause candidates, and incident lifecycle history.

**Understand:**
- How a React component represents a section of the UI.
- How props pass data between components.
- How React state controls interactive UI.
- How Axios communicates with a REST API.
- How an API key is attached to authenticated requests.
- Why loading, error, empty, and success states should be handled separately.
- Why the frontend should display backend results rather than inventing sample operational data.
- Why authentication and authorization must remain enforced by the backend.
- How a chart translates telemetry records into a visual representation.
- Why a frontend build check is important before deployment.

## Current implementation status

| Area | Status |
|---|---|
| Backend foundation and database | Implemented |
| Tenant and API key foundations | Implemented |
| Telemetry ingestion and querying | Implemented |
| Statistical anomaly detection | Implemented |
| Incident correlation | Implemented |
| Service dependencies | Implemented |
| Root-cause ranking and explanations | Implemented |
| Investigation timeline | Implemented |
| Incident lifecycle and audit history | Implemented |
| Service discovery API | Implemented |
| React frontend and backend integration | Implemented |
| Advanced ML and deep learning | Future work |
| GenAI-assisted investigations | Future work |
| Production cloud deployment | Future work |

**Latest reported verification:**
- Backend: 89 tests passed in the latest reported full test run.
- Frontend: `npm run build` completed successfully in the latest reported frontend verification.

These results describe the reported development checks, not production deployment validation.

## Questions to test your understanding

1. What is the difference between authentication and authorization?
2. Why does the API derive organization identity from the API key?
3. What does a composite foreign key protect that a simple foreign key may not?
4. Why must metric series be separated by labels?
5. What is the difference between a lookback window and a correlation window?
6. Why is incident correlation not proof of causation?
7. In `A → B`, which service is the caller?
8. Why is a root-cause score not a probability?
9. What is the difference between `ANOMALY` and `ANOMALY_CONTEXT`?
10. Why are lifecycle transitions recorded as events?
11. Why does a duplicate trace span roll back the entire batch?
12. Which layer should own business logic: router, schema, service, or model?
13. Why should tenant authorization be enforced in backend database queries?
14. What is the difference between telemetry ingestion and telemetry querying?
15. Why should an API return a total count alongside paginated records?
16. Why should the frontend distinguish loading, error, and empty states?
17. Why should the frontend not be trusted to enforce tenant isolation?
18. Why is a deterministic heuristic a useful starting point before introducing ML?

## How to use this notebook

For each milestone:

1. Read the matching service and router.
2. Read the relevant schema and model.
3. Understand the request-to-database flow.
4. Run the focused tests.
5. Explain the design in your own words.
6. Identify at least one limitation or possible improvement.
7. Only then move to the next milestone.

The objective is not just to finish TraceWise. It is to understand why each engineering decision exists and be able to explain the system confidently in a technical interview.

