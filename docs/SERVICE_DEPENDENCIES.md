
# TraceWise — Service Dependency API

## Overview

Service dependencies describe relationships between services.

Direction convention:

- source_service_id: caller or dependent service
- target_service_id: called service or dependency

Example:

Payment API -> Database

A dependency represents topology information. It does not prove that the target service caused an incident.

## Authentication

Every endpoint requires the X-API-Key header.

Required scopes:

- dependencies:read
- dependencies:write

Organization-wide keys can access all environments within their organization.

Environment-scoped keys can only access their assigned environment.

## Create a dependency

POST /api/v1/dependencies

Request:

{
  "environment_id": "ENVIRONMENT_UUID",
  "source_service_id": "SOURCE_SERVICE_UUID",
  "target_service_id": "TARGET_SERVICE_UUID",
  "dependency_type": "calls"
}

Success: 201 Created

Possible errors:

- 401: Invalid API key
- 403: Missing permission
- 404: Environment or service unavailable in permitted scope
- 409: Duplicate dependency
- 422: Invalid request

## List dependencies

GET /api/v1/dependencies

Optional query parameters:

- environment_id
- source_service_id
- target_service_id
- dependency_type
- limit
- offset

Success: 200 OK

## Delete a dependency

DELETE /api/v1/dependencies/{dependency_id}

Success: 204 No Content

## Security guarantees

- Organization isolation
- Environment isolation
- Environment-aware composite foreign keys
- Duplicate relationship protection
- Self-dependency protection
- Scope-based authorization
