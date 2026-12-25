# TraceWise Learning Notes and Backend Milestones

This file is a living engineering notebook. It records what the backend does and the concepts worth understanding—not just a checklist of completed code.

## Milestone 1 — Backend foundation

**Built:** FastAPI application structure, configuration, SQLAlchemy database setup, PostgreSQL connection, Alembic migrations, and health endpoint.

**Understand:**
- What an HTTP router does.
- Why request schemas are separate from ORM models.
- How a SQLAlchemy session manages a transaction.
- Why migrations are needed after schema changes.

## Milestone 2 — Tenant and resource foundation

**Built:** Organizations, environments, services, API keys, and supporting identity/resource relationships.

**Understand:**
- Tenant isolation.
- Organization-wide versus environment-scoped API keys.
- Why a client must not be trusted to provide its own organization ID.
- Why composite foreign keys can enforce tenant-consistent relationships.

## Milestone 3 — Telemetry ingestion and querying

**Built:** Batch endpoints for logs, metrics, and traces, plus query endpoints with filters and pagination.

**Understand:**
- Logs, metrics, and trace spans are different telemetry primitives.
- Timezone-aware timestamps avoid ambiguous time comparisons.
- Batch writes should be transactional.
- Append-only event data differs from mutable resource state.

## Milestone 4 — Statistical anomaly detection

**Built:** A metric-series detector using a historical baseline, mean, population standard deviation, and Z-score severity thresholds.

**Understand:**
- Baseline versus detection window.
- Why metric labels define separate series.
- Why population standard deviation is used in the current implementation.
- Why a zero-variance baseline needs explicit handling.
- Why a heuristic Z-score is not a probability or a production accuracy claim.

## Milestone 5 — Incident correlation

**Built:** Time-window grouping of eligible open anomalies, incident creation, evidence association, and safeguards for repeat/concurrent requests.

**Understand:**
- Correlation window versus lookback window.
- Why groups are measured from the first anomaly rather than unlimited gap-chaining.
- Idempotency and duplicate evidence.
- Row locking and database uniqueness constraints.
- Why correlation is not causation.

## Milestone 6 — Service dependencies

**Built:** Environment-aware dependency create/list/delete API and database constraints.

**Understand:**
- Edge direction: caller/source -> called dependency/target.
- Why dependency edges must be environment-aware.
- Why self-dependencies and duplicate edges are rejected.
- Why topology provides context rather than causal proof.

## Milestone 7 — Root-cause ranking

**Built:** Deterministic weighted heuristic ranking based on temporal precedence, dependency relevance, severity, and evidence coverage.

| Factor | Weight |
|---|---:|
| Temporal precedence | 0.25 |
| Dependency relevance | 0.35 |
| Severity | 0.25 |
| Evidence coverage | 0.15 |

**Understand:**
- Why normalized factors are combined with explicit weights.
- Why direct and contextual evidence are distinguished.
- Why the score is not a calibrated probability.
- Why simultaneous timestamps provide weak temporal ordering.
- Why ranking is a hypothesis-generation aid, not a causal engine.

## Milestone 8 — Investigation timeline and explanation

**Built:** Timeline events for incident creation and anomaly evidence, plus investigation summary and explanations.

**Understand:**
- Evidence provenance.
- Original evidence (`ANOMALY`) versus contextual evidence (`ANOMALY_CONTEXT`).
- How an investigation UI can communicate what is observed versus inferred.

## Milestone 9 — Incident lifecycle and audit history

**Built:** Acknowledgement, investigation status, resolve, reopen, and close transitions, with `IncidentEvent` audit records.

**Understand:**
- State machines and valid transitions.
- Why lifecycle changes should be auditable.
- Why lifecycle investigation is separate from root-cause analysis.
- Why row-level locking protects concurrent transitions.

## Milestone 10 — Correlation hardening

**Built:** Duplicate incident prevention, attachment to existing active incidents, evidence deduplication, severity escalation, and protections against silently reopening resolved/closed incidents.

**Understand:**
- Idempotent APIs.
- Concurrency and transaction boundaries.
- Severity can change while lifecycle status remains unchanged.
- Why an incident is a durable record, not just a temporary grouping.

## Milestone 11 — Telemetry ingestion reliability and hardening

**Built:** Strict telemetry payload validation, bounded metadata, 500-record batch limit, transactional rollback behavior, and predictable duplicate trace-span conflict handling.

**Understand:**
- Why JSON metadata needs size and nesting limits.
- Why one failed trace span should roll back the entire submitted trace batch under the chosen contract.
- Why a duplicate trace span is an HTTP 409 conflict.
- Why accepted counts are returned only after successful commit.
- Why logs and metrics remain append-only.

**Latest test status:** The developer reported 81 tests passing after this milestone on 25 December 2026.

## Questions to test your understanding

1. What is the difference between authentication and authorization?
2. Why does the API derive organization identity from the API key?
3. What does a composite foreign key protect that a simple foreign key may not?
4. Why must metric series be separated by labels?
5. What is the difference between a lookback window and a correlation window?
6. Why is incident correlation not proof of causation?
7. In `A -> B`, which service is the caller?
8. Why is root-cause score not a probability?
9. What is the difference between `ANOMALY` and `ANOMALY_CONTEXT`?
10. Why are lifecycle transitions recorded as events?
11. Why does a duplicate trace span roll back the entire batch?
12. Which layer should own business logic: router, schema, service, or model?

## How to use this notebook

For each milestone:
1. Read the matching service and router.
2. Read the relevant schema and model.
3. Run the focused tests.
4. Explain the design in your own words.
5. Only then move to the next milestone.
