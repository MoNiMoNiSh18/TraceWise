# TraceWise — Service Dependency API

## 1. Overview

Service dependencies describe relationships between services within an environment.

They provide topology information that helps TraceWise understand how applications and infrastructure components interact.

### Direction convention

- `source_service_id`: caller or dependent service.
- `target_service_id`: called service or dependency.

Example:

```text
Payment API -> Database
```

This means the Payment API calls the Database.

If the Payment API experiences an incident, the Database may be a relevant upstream dependency during investigation.

A dependency represents topology information. It does not prove that the target service caused an incident.

## 2. Authentication and authorization

Every endpoint requires the `X-API-Key` header.

Required scopes:

- `dependencies:read` for listing dependencies.
- `dependencies:write` for creating and deleting dependencies.

### Organization-scoped keys

Organization-wide keys can access permitted resources across environments within their organization.

### Environment-scoped keys

Environment-scoped keys can only access resources in their assigned environment.

Every operation must validate the authenticated organization's ownership and applicable environment boundaries.

## 3. Create a dependency

**Endpoint**

`POST /api/v1/dependencies`

**Required scope**

`dependencies:write`

**Request**

```json
{
  "environment_id": "ENVIRONMENT_UUID",
  "source_service_id": "SOURCE_SERVICE_UUID",
  "target_service_id": "TARGET_SERVICE_UUID",
  "dependency_type": "calls"
}
```

**Success response**

`201 Created`

The dependency is created only when:

- The environment belongs to the authenticated organization.
- Both services belong to the permitted organization and environment.
- The source and target services are different.
- The relationship does not already exist.

**Possible errors**

| Status | Meaning |
|---|---|
| 401 | Invalid or missing API key |
| 403 | Missing permission |
| 404 | Environment or service unavailable in permitted scope |
| 409 | Duplicate dependency |
| 422 | Invalid request |

## 4. List dependencies

**Endpoint**

`GET /api/v1/dependencies`

**Required scope**

`dependencies:read`

Optional query parameters:

| Parameter | Purpose |
|---|---|
| `environment_id` | Filter by environment |
| `source_service_id` | Filter by caller service |
| `target_service_id` | Filter by called dependency |
| `dependency_type` | Filter by relationship type |
| `limit` | Maximum number of returned records |
| `offset` | Pagination offset |

**Success response**

`200 OK`

The endpoint returns dependencies within the authenticated organization's permitted scope.

Environment-scoped keys cannot use filters to access another environment.

## 5. Delete a dependency

**Endpoint**

`DELETE /api/v1/dependencies/{dependency_id}`

**Required scope**

`dependencies:write`

**Success response**

`204 No Content`

The operation removes the relationship without deleting either service.

The dependency must belong to the authenticated organization's permitted scope.

## 6. Database relationship

Dependencies are persisted using the `ServiceDependency` SQLAlchemy model.

The relationship contains:

- Organization identity.
- Environment identity.
- Source service identity.
- Target service identity.
- Dependency type.
- Creation timestamp.

The database uses tenant-aware relationships and composite foreign keys to reinforce organization and environment consistency.

Duplicate relationship protection and self-dependency protection prevent invalid topology records.

Read:

- `backend/app/models/telemetry.py`
- `backend/app/services/service_dependencies.py`
- `backend/app/api/v1/dependencies.py`
- `backend/app/schemas/dependency.py`

## 7. Security guarantees

The dependency API enforces:

- Organization isolation.
- Environment isolation.
- Scope-based authorization.
- Environment-aware composite foreign keys.
- Duplicate relationship protection.
- Self-dependency protection.
- Resource ownership validation.

Database constraints complement application authorization. They do not replace it.

## 8. Relationship with root-cause investigation

The dependency graph is consumed by the root-cause ranking workflow.

During investigation, TraceWise:

1. Identifies services associated with the incident.
2. Retrieves relevant direct dependency relationships.
3. Considers nearby anomaly observations from related services.
4. Uses dependency relevance as one of the ranking factors.
5. Includes supporting evidence and explanations in the investigation results.

The dependency relationship contributes to the ranking heuristic, but it is not proof of causality.

The current ranking implementation considers direct dependency neighbors rather than unrestricted multi-hop traversal.

See `docs/ROOT_CAUSE_RANKING.md` for the ranking methodology.

## 9. Current limitations and future improvements

The current dependency model focuses on explicit service-to-service relationships.

Potential future improvements include:

- Automatic dependency discovery from distributed traces.
- Dependency graph visualization and traversal.
- Multi-hop dependency analysis.
- Dependency health and availability tracking.
- Historical dependency changes.
- More detailed relationship types.

These improvements should build on the existing environment-aware and tenant-safe relationship model.