# TraceWise — Root-Cause Ranking

## 1. Objective

The root-cause ranking engine converts incident evidence and relevant service context into a ranked list of possible root causes.

It produces evidence-backed hypotheses, not confirmed causal conclusions.

The purpose is to help engineers identify which services deserve investigation first, while keeping the reasoning transparent and explainable.

The ranking engine currently uses a deterministic weighted heuristic rather than a trained machine-learning model.

## 2. Investigation workflow

The investigation process follows these steps:

1. Load an incident within the authenticated organization and environment.
2. Retrieve the anomaly evidence already associated with that incident.
3. Identify the impacted services.
4. Find direct service dependencies in the same environment.
5. Retrieve nearby anomalies within the configured investigation time window.
6. Attach nearby observations as `ANOMALY_CONTEXT` evidence.
7. Group relevant observations by service.
8. Calculate normalized ranking factors.
9. Combine the factors using the configured weights.
10. Persist ranked `RootCauseCandidate` records.

The workflow preserves original incident evidence separately from contextual observations.

Repeated investigations reuse applicable contextual evidence rather than creating unnecessary duplicates, and refresh the saved candidate ranking.

## 3. Ranking factors

The current implementation uses four weighted factors.

| Factor | Weight | Meaning |
|---|---:|---|
| Temporal precedence | 0.25 | Earlier anomaly observations receive stronger temporal relevance |
| Dependency relevance | 0.35 | A called dependency receives stronger topology relevance |
| Anomaly severity | 0.25 | Higher anomaly severity increases the score |
| Evidence coverage | 0.15 | More supporting observations increase the score |

The weighted score is:

```text
score =
    0.25 * temporal
  + 0.35 * dependency
  + 0.25 * severity
  + 0.15 * coverage
```

Each factor is normalized before the weighted combination.

The result is a deterministic heuristic score, not a calibrated probability.

## 4. Temporal precedence

Temporal precedence evaluates when relevant anomaly observations occurred.

An observation that occurred earlier than other observations may be more relevant as a potential upstream signal.

The current implementation uses anomaly timestamps to calculate temporal relevance.

An important edge case is when observations occur at effectively the same time. If the temporal span is too small to establish meaningful ordering, the implementation uses a neutral temporal score of `0.5`.

This avoids assigning artificial temporal importance to services when their observations are effectively simultaneous.

Temporal precedence is a ranking signal, not proof of causality.

## 5. Dependency relevance

TraceWise represents a call relationship as:

`source_service_id -> target_service_id`

The source is the caller. The target is the called dependency.

For example:

```text
Payment API -> Database
```

If the Payment API experiences an anomaly, the Database may be a plausible upstream source of the symptoms.

The current implementation considers direct dependency neighbors in the same environment.

Dependency relevance is a topology-based signal. A dependency relationship does not prove that the target caused the incident.

The ranking engine does not currently perform unrestricted multi-hop dependency analysis.

## 6. Anomaly severity

Severity represents the relative seriousness assigned by the anomaly detection workflow.

Higher-severity observations contribute more strongly to the ranking.

The detector uses Z-score-based thresholds:

| Absolute Z-score | Severity |
|---|---|
| 2 or greater | LOW |
| 3 or greater | MEDIUM |
| 4 or greater | HIGH |
| 6 or greater | CRITICAL |

The ranking engine uses anomaly severity as one input. It does not interpret severity as a probability of failure or as independent proof of root cause.

## 7. Evidence coverage

Evidence coverage measures how much supporting anomaly evidence exists for a candidate service.

The implementation distinguishes between direct incident evidence and contextual observations.

- Direct `ANOMALY` evidence receives weight `1.0`.
- Contextual `ANOMALY_CONTEXT` evidence receives weight `0.5`.

This prevents nearby observations from being treated as equally strong as anomalies that originally contributed to the incident.

Contextual evidence improves investigation coverage but must not be presented as original incident evidence.

## 8. Evidence types

TraceWise currently distinguishes two important evidence types:

### `ANOMALY`

Original anomaly evidence attached to the incident during correlation.

It represents the observations that contributed to the incident being created or updated.

### `ANOMALY_CONTEXT`

Nearby anomaly observations added during root-cause investigation.

These observations provide additional service and timing context.

They may help explain an incident, but they did not necessarily trigger it.

The investigation timeline and summary should preserve this distinction.

## 9. Candidate ranking and persistence

After calculating the normalized factors, the engine combines them into a final score.

Candidates are ordered by their resulting scores and persisted as `RootCauseCandidate` records.

The investigation endpoint can be run again as new evidence becomes available. The ranking should reflect the latest investigation results rather than accumulating duplicate candidate records.

A candidate's rank indicates its relative position within the current investigation, not a confirmed causal conclusion.

## 10. API

### Run an investigation

`POST /api/v1/incidents/{incident_id}/investigate`

- Requires `incidents:write`.
- Loads the authorized incident.
- Collects direct and contextual evidence.
- Calculates candidate ranking factors.
- Persists the resulting candidates.
- Returns the investigation results.

### Retrieve saved candidates

`GET /api/v1/incidents/{incident_id}/root-causes`

- Requires `incidents:read`.
- Retrieves the saved candidate ranking for the incident.

The incident must belong to the authenticated organization and permitted environment.

## 11. Interpretation guidelines

A high-ranked candidate means that the service has stronger support under the current ranking rules.

It does not mean:

- The service is definitively responsible.
- The score represents a percentage probability.
- A dependency relationship proves a causal link.
- Earlier timestamps establish a causal sequence.
- Contextual observations were part of the original incident evidence.

Engineers should inspect the underlying observations, service topology, timestamps, and investigation explanations before reaching a conclusion.

## 12. Current limitations

The current implementation has several deliberate limitations:

- Only direct dependency neighbors are considered.
- The ranker uses anomaly timestamps and severity, not trace-span causality.
- The score is deterministic and heuristic, not a calibrated probability.
- The detector does not fully model seasonality or changing baselines.
- Contextual evidence is based on nearby anomaly observations.
- The current ranking weights have not been validated against a labeled incident dataset.

## 13. Future improvements

Potential improvements include:

- Trace-span relationships and distributed request paths.
- Log-based evidence and error-pattern analysis.
- Metric trends rather than isolated anomaly observations.
- Multi-hop dependency analysis.
- Seasonality-aware anomaly detection.
- Evaluation against known incidents and labeled root causes.
- Learned ranking models once sufficient validated data is available.

Any future model should retain evidence traceability and explainability rather than replacing them with an opaque prediction.