
## Batch 7 — Root-Cause Ranking

### What I implemented

TraceWise can now investigate an incident and rank services using anomaly evidence and service dependency information.

### Concepts to remember

1. **Temporal precedence:** An anomaly detected earlier may be relevant to a later symptom, but timing alone does not prove causation.
2. **Dependency relevance:** If Payment API calls Database, Database is a possible upstream source of Payment API symptoms.
3. **Evidence coverage:** More observations provide more supporting evidence, although quantity does not automatically mean correctness.
4. **Weighted heuristic:** Several normalized signals are combined using explicit weights.
5. **Contextual evidence:** ANOMALY_CONTEXT represents nearby observations that were not part of the original incident evidence.
6. **Idempotency:** Re-running an investigation reuses contextual evidence and replaces the previous candidate ranking.

### Questions I should be able to answer

- Why is the ranking score not a probability?
- Why do we need dependency direction?
- Why are original and contextual evidence stored separately?
- Why do we filter by both organization and environment?
- What would trace-span data add to this investigation?

### Implementation status

Record the actual test results and any debugging fixes here after completing this batch.
