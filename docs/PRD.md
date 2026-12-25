# TraceWise — Product Requirements Document

## Product vision

Build a cloud reliability and root-cause intelligence platform that helps developers understand service failures by correlating telemetry, anomalies, service topology, and evidence.

## Problem

When a production service fails, engineers often have to manually move between logs, metrics, traces, dashboards, and service maps. The relevant evidence may be fragmented, and an early symptom can be mistaken for the root cause.

## Intended users

- Developers responsible for services.
- Site reliability and platform engineers.
- Small engineering teams that need a unified incident investigation workflow.

## Product principles

1. Evidence before explanation.
2. Separate observed facts from inferred hypotheses.
3. Preserve tenant and environment isolation.
4. Explain why a candidate was ranked.
5. Prefer a small, understandable architecture until scale requires more.
6. Evaluate ML/AI components rather than presenting heuristic scores as accuracy or probability.

## MVP capabilities

### Backend — implemented

- Scoped API-key access.
- Tenant-aware organization, environment, and service resources.
- Log, metric, and trace ingestion and querying.
- Statistical metric anomaly detection.
- Anomaly correlation into incidents.
- Service dependency management.
- Explainable heuristic root-cause ranking.
- Incident summary, timeline, lifecycle, and audit history.
- Ingestion validation and transaction hardening.

### Frontend — planned

- Dashboard overview.
- Service and environment navigation.
- Telemetry exploration.
- Anomaly list and detail views.
- Incident list and lifecycle controls.
- Investigation summary, timeline, evidence, and ranked root-cause candidates.
- Service dependency visualization.

### Advanced intelligence — planned

- Evaluation dataset with labeled incident scenarios.
- Stronger statistical/ML anomaly detection.
- Trace-aware dependency and causal context.
- Evidence retrieval and LLM-assisted investigation.
- Grounded summaries with source evidence and uncertainty.

## Non-functional requirements

- Tenant and environment isolation.
- Strict request validation.
- Transactional writes.
- Explicit API scopes.
- Auditability of incident lifecycle changes.
- Pagination for list/query endpoints.
- Tests for core workflows and security boundaries.
- Clear distinction between heuristic ranking and calibrated probability.

## Out of scope for current backend MVP

- Kafka or other streaming infrastructure.
- Kubernetes orchestration.
- Microservice decomposition.
- Production billing and quotas.
- Fully autonomous remediation.
- Claims of causal certainty from correlation or heuristic ranking.

## Current status

The backend MVP workflows are implemented. The latest user-reported test run passed 81 tests. Frontend, advanced AI, public cloud deployment, and production operational controls remain future work.
