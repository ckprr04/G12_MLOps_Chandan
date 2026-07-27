# API Design

## API principles

- Resource-oriented URLs under `/api/v1`
- Typed request and response models
- HTTP 202 for accepted asynchronous commands
- Idempotency key required for deployment and rollback commands
- Backend-generated `allowed_actions`
- Tenant derived from authenticated context, never request body
- Consistent error envelope and correlation header
- Pagination on collection endpoints

The executable schema is exported to `docs/openapi.json` and is also available at `/docs`.

## Endpoint inventory

### Registry and governance

```text
POST /api/v1/models
GET  /api/v1/models
GET  /api/v1/models/{model_id}
POST /api/v1/models/{model_id}/versions
GET  /api/v1/models/{model_id}/versions
GET  /api/v1/models/{model_id}/versions/{version}
POST /api/v1/models/{model_id}/versions/{version}/validate
POST /api/v1/models/{model_id}/versions/{version}/approvals
GET  /api/v1/models/{model_id}/versions/compare/result?left=&right=
```

### Deployment operations

```text
POST /api/v1/deployments
GET  /api/v1/deployments
GET  /api/v1/deployments/{deployment_id}
GET  /api/v1/deployments/{deployment_id}/events
POST /api/v1/deployments/{deployment_id}/retry
POST /api/v1/deployments/{deployment_id}/rollback
```

### Monitoring and operations

```text
GET /api/v1/models/{model_id}/metrics
GET /api/v1/models/{model_id}/monitoring-summary
GET /api/v1/health
GET /api/v1/health/live
GET /api/v1/health/ready
```

## Deployment request

```http
POST /api/v1/deployments
Idempotency-Key: 53a2a31a-...
X-User-ID: operator-123
X-Tenant-ID: plant-group-a
X-Roles: production_operator
Content-Type: application/json
```

```json
{
  "model_id": "pump-failure-predictor",
  "version": "2.0.0",
  "environment": "production"
}
```

Response:

```http
HTTP/1.1 202 Accepted
X-Correlation-ID: corr-e921...
```

```json
{
  "id": "dep_...",
  "model_slug": "pump-failure-predictor",
  "version": "2.0.0",
  "environment": "production",
  "operation": "DEPLOY",
  "status": "REQUESTED",
  "attempts": [],
  "events": [
    {
      "event_type": "deployment_requested",
      "new_status": "REQUESTED"
    }
  ],
  "allowed_actions": []
}
```

## Idempotency behavior

| Situation | Response |
|---|---|
| First key/payload | Create deployment, return 202 |
| Same key and same canonical payload | Return original deployment, no side effect |
| Same key and different payload | 409 `IDEMPOTENCY_KEY_REUSED` |

The database uniqueness boundary is `(tenant_id, operation, idempotency_key)`.

## Error envelope

```json
{
  "error": {
    "code": "VERSION_NOT_APPROVED",
    "message": "Version 1.1.0 is not approved for Production deployment.",
    "details": {
      "approval_status": "PENDING"
    },
    "correlation_id": "corr-123"
  }
}
```

Recommended status mapping:

| Condition | HTTP status |
|---|---:|
| Created resource | 201 |
| Async command accepted | 202 |
| Invalid request | 422 |
| Unauthenticated | 401 |
| Unauthorized role | 403 |
| Missing resource | 404 |
| Lifecycle/idempotency/concurrency conflict | 409 |
| Unexpected server error | 500 |

## Pagination and filtering

Current implementation supports page/page-size and basic filters. For 10,000+ models, evolve list endpoints to cursor pagination with a stable `(updated_at, id)` cursor.

Example:

```text
GET /api/v1/models?page=1&page_size=25&search=pump
GET /api/v1/deployments?status=FAILED&environment=production
```

## API evolution

- Maintain additive backward-compatible changes within v1.
- Deprecate fields before removal.
- Publish generated client types for Angular.
- Use ETag/`If-Match` for interactive optimistic updates when version editing is added.
- Use signed webhook or event delivery for integrations rather than making consumers poll indefinitely.
