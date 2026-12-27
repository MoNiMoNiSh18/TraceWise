# TraceWise — Product Requirements Document

## 1. Product vision

Build a cloud reliability and root-cause intelligence platform that helps developers understand service failures by correlating telemetry, anomalies, service topology, and supporting evidence.

TraceWise aims to move incident investigation beyond isolated alerts by bringing relevant observations and service relationships into one explainable workflow.

## 2. Problem statement

When a production service fails, engineers often have to manually move between logs, metrics, traces, dashboards, and service maps.

Relevant evidence may be fragmented across different tools. An early symptom can be mistaken for the root cause, while dependencies and related anomalies may be overlooked.

TraceWise addresses this problem by collecting telemetry, detecting unusual behavior, correlating observations into incidents, and ranking possible root causes using explainable evidence.

## 3. Intended users

- Developers responsible for applications and services.
- Site reliability engineers.
- Platform and infrastructure engineers.
- Small engineering teams that need a unified incident investigation workflow.

## 4. Product principles

1. **Evidence before explanation:** Every investigation should be grounded in recorded observations.
2. **Facts before hypotheses:** Separate observed facts from inferred explanations.
3. **Tenant isolation:** Preserve organization and environment boundaries throughout the system.
4. **Explainability:** Show why a candidate was ranked and which evidence supports it.
5. **Practical architecture:** Prefer a small, understandable architecture until actual scale requires more.
6. **Honest AI evaluation:** Evaluate ML and AI components rather than presenting heuristic scores as accuracy or probability.
7. **Human oversight:** Investigation results support engineering decisions; they do not establish causal certainty or independently authorize remediation.

## 5. Current MVP capabilities

### 5.1 Backend — implemented

**Identity and resource management**

- Organization-aware resource ownership.
- Environment-scoped and organization-scoped API keys.
- Hashed API-key storage.
- Explicit API scope authorization.
- Service listing with environment filtering and pagination.

**Telemetry**

- Log ingestion and querying.
- Metric ingestion and querying.
- Trace-span ingestion and querying.
- Batch validation and bounded request sizes.
- Tenant-aware resource authorization.
- Transaction rollback on ingestion failures.
- Duplicate trace-span protection.

**Reliability detection**

- Statistical metric anomaly detection using baseline comparisons and Z-scores.
- Severity classification.
- Anomaly deduplication.
- Incident correlation using temporal proximity.
- Attachment of eligible anomalies to active incidents.
- Duplicate incident and evidence protection.

**Service topology**

- Environment-aware service dependency relationships.
- Dependency creation, listing, and deletion.
- Organization and environment isolation.
- Dependency context for investigation.

**Incident investigation**

- Deterministic weighted root-cause ranking.
- Temporal, dependency, severity, and evidence-coverage factors.
- Original and contextual evidence separation.
- Investigation timeline and summary.
- Ranked root-cause candidates with explanations.

**Incident lifecycle**

- Acknowledge.
- Investigate.
- Resolve.
- Reopen.
- Close.
- Incident lifecycle audit history.

### 5.2 Frontend — implemented

A React and TypeScript dashboard connects to the FastAPI backend through a centralized API client.

Implemented views include:

- Dashboard overview with live platform data.
- Services monitoring.
- Telemetry exploration.
- Anomaly listing and filtering.
- Incident listing and filtering.
- Service dependency management.
- Incident investigation workspace.

The investigation workspace brings together incident details, evidence, timeline events, root-cause candidates, explanations, and lifecycle history.

The frontend uses backend API responses rather than relying on hardcoded demonstration data for the implemented monitoring workflows.

### 5.3 Testing and verification

The backend has a regression test suite covering core workflows and security boundaries.

The latest reported full backend test run passed **89 tests**. The frontend production build was also reported successful using `npm run build`.

These results represent the latest reported local verification, not a guarantee of production readiness.

## 6. Functional requirements

The following requirements describe the behavior expected from the MVP.

| Area | Requirement |
|---|---|
| Authentication | Authenticate requests using API keys |
| Authorization | Enforce scopes and tenant boundaries |
| Resources | List permitted services and environments |
| Ingestion | Accept validated log, metric, and trace batches |
| Querying | Retrieve telemetry using filters and pagination |
| Detection | Identify unusual metric behavior |
| Correlation | Group eligible anomalies into incidents |
| Dependencies | Maintain environment-aware service relationships |
| Investigation | Rank possible root causes using supporting evidence |
| Timeline | Present incident-related events chronologically |
| Lifecycle | Support controlled incident state transitions |
| Audit | Preserve incident lifecycle history |
| Dashboard | Present live backend data through a unified interface |

## 7. Non-functional requirements

### Security

- Organization and environment isolation.
- Hashed API-key storage.
- Explicit scope-based authorization.
- Strict request validation.
- No exposure of raw API keys in logs or source control.

### Reliability

- Transactional writes.
- Batch rollback on failed ingestion.
- Duplicate protection for telemetry and correlation workflows.
- Concurrency-safe incident correlation.
- Consistent incident lifecycle transitions.

### Performance and scalability

- Pagination for list and query endpoints.
- Database indexes for common access patterns.
- Bounded ingestion batch sizes.
- A modular architecture that can evolve as workload requirements become clearer.

### Maintainability

- Separation of API routes, schemas, services, and persistence models.
- Alembic-managed database migrations.
- Automated regression tests.
- Explainable investigation logic.
- Documentation that distinguishes implemented functionality from planned work.

### Observability and explainability

- Clear distinction between original and contextual evidence.
- Visible ranking factors and explanations.
- Explicit limitations of heuristic scores.
- Clear loading, error, and empty states in the frontend.

## 8. Advanced intelligence roadmap

The current MVP uses statistical anomaly detection and deterministic heuristic ranking. Advanced AI is a future development stage.

### 8.1 Evaluation foundation

- Build a labeled incident evaluation dataset.
- Define known root-cause scenarios.
- Measure detection quality and false-positive rates.
- Evaluate ranking quality against known incident causes.
- Establish reproducible benchmarks.

### 8.2 Stronger anomaly detection

- More robust statistical baselines.
- Seasonality-aware detection.
- Adaptive baselines.
- ML-based anomaly detection.
- Evaluation across different service and metric patterns.

### 8.3 Trace-aware investigation

- Distributed trace relationship analysis.
- Request-path reconstruction.
- Better dependency discovery.
- Multi-hop dependency context.
- Correlation of trace, metric, and log evidence.

### 8.4 GenAI-assisted investigation

- Evidence retrieval.
- LLM-assisted incident explanations.
- Grounded summaries with source evidence.
- Explicit uncertainty and limitations.
- Context-aware investigation assistance.

AI-generated explanations must remain grounded in available evidence. The system must not invent observations, claim unsupported causality, or present model confidence as verified accuracy.

## 9. Production readiness roadmap

The current local MVP is not equivalent to a production-hardened cloud service.

Future production requirements include:

- Public cloud deployment.
- Managed database infrastructure.
- Secure secret management.
- HTTPS and production CORS configuration.
- User authentication and organization membership workflows.
- Background processing where workload requires it.
- Telemetry retention and storage management.
- Monitoring of TraceWise itself.
- Backup and recovery procedures.
- Rate limits, quotas, and usage controls.
- Production security and operational testing.

## 10. Deliberate non-goals

The current MVP does not require:

- Kafka or other distributed streaming infrastructure.
- Kubernetes orchestration.
- Microservice decomposition.
- Production billing and quotas.
- Fully autonomous remediation.
- Claims of causal certainty from correlation or heuristic ranking.

These should be reconsidered only when actual product requirements justify the added complexity.

## 11. Current project status

TraceWise has progressed from a backend-only foundation to a working local full-stack MVP.

| Component | Status |
|---|---|
| Backend API | Implemented |
| PostgreSQL persistence | Implemented |
| Tenant-aware authorization | Implemented |
| Telemetry ingestion and querying | Implemented |
| Anomaly detection | Implemented |
| Incident correlation | Implemented |
| Service dependencies | Implemented |
| Root-cause ranking | Implemented |
| Investigation timeline and summary | Implemented |
| Incident lifecycle and audit history | Implemented |
| React dashboard | Implemented |
| Frontend-backend integration | Implemented |
| Backend regression tests | 89 passing in latest reported run |
| Frontend production build | Successfully reported |
| Advanced ML and GenAI | Planned |
| Public cloud deployment | Planned |
| Production operational controls | Planned |

The immediate next stage is end-to-end validation, documentation completion, and deployment preparation before expanding into advanced intelligence features.