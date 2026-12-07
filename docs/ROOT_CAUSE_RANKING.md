
# TraceWise — Root-Cause Ranking

## Objective

Convert incident evidence into a ranked list of possible root causes. The system produces evidence-backed hypotheses, not confirmed causal conclusions.

## Investigation workflow

1. Load an incident within the authenticated organization and environment.
2. Retrieve the anomaly evidence already associated with that incident.
3. Identify the impacted services.
4. Find direct service dependencies in the same environment.
5. Retrieve nearby anomalies within a configurable time window.
6. Attach nearby observations as ANOMALY_CONTEXT evidence.
7. Group observations by service.
8. Calculate normalized ranking factors.
9. Persist ranked RootCauseCandidate records.

## Ranking factors

| Factor | Weight | Meaning |
|---|---:|---|
| Temporal precedence | 0.25 | Earlier anomaly observations rank higher |
| Dependency relevance | 0.35 | A called dependency receives the strongest topology score |
| Anomaly severity | 0.25 | Higher anomaly severity increases the score |
| Evidence coverage | 0.15 | More supporting observations increase the score |

Weighted score:

score = 0.25 * temporal_precedence
      + 0.35 * dependency_relevance
      + 0.25 * anomaly_severity
      + 0.15 * evidence_coverage

The result is a deterministic heuristic, not a calibrated probability.

## Dependency direction

TraceWise represents a call relationship as:

source_service_id -> target_service_id

The source is the caller. The target is the called dependency.

For example:

Payment API -> Database

The Database can be a plausible upstream source of Payment API symptoms.

## Evidence types

- ANOMALY: original anomaly evidence used to create the incident.
- ANOMALY_CONTEXT: nearby anomaly observations added during investigation.

Context evidence must not be presented as original incident evidence.

## API

POST /api/v1/incidents/{incident_id}/investigate

Requires incidents:write. Runs the investigation and persists candidates.

GET /api/v1/incidents/{incident_id}/root-causes

Requires incidents:read. Retrieves the saved candidate ranking.

## Current limitations

- Only direct dependency neighbors are considered.
- The ranker uses anomaly timestamps and severity, not trace-span causality.
- The score is not a probability.
- The current detector does not fully model seasonality or changing baselines.
- Future versions should incorporate trace relationships, log evidence, metric trends, and evaluation against known incidents.
