# Architecture

## Context

The platform is an operational control plane for industrial machine-learning models. It manages metadata, governance, desired deployment state, workflow history and monitoring summaries. Actual model inference belongs to an external data plane.

## Scope and architectural principles

1. Correct lifecycle and audit behavior is more important than maximum service decomposition.
2. Long-running work must be durable and asynchronous.
3. External side effects must be idempotent and reconcilable.
4. Authorization and lifecycle policy are backend responsibilities.
5. The initial architecture should be operable by a small team.
6. Boundaries should permit later extraction without paying distributed-system cost immediately.

## Architecture overview

![Architecture diagram](architecture-diagram.png)

```mermaid
flowchart LR
    U[Operator] --> A[Angular SPA]
    A -->|REST + correlation ID| API[FastAPI API]
    IDP[Enterprise OIDC in production] --> API
    API --> POL[Application and domain policies]
    POL --> DB[(PostgreSQL)]
    DB --> W[Deployment worker]
    W --> R[Runtime adapter]
    R --> K[Fake runtime / KServe / SageMaker]
    W --> DB
    REC[Reconciliation loop] --> R
    REC --> DB
    K --> T[Telemetry platform]
    T --> API
```

## Component responsibilities

### Angular SPA

- Inventory and search
- Version details and governance actions
- Deployment request and status polling
- Attempt and event timeline
- Monitoring summary and history
- Error/correlation presentation

The UI consumes DTOs and `allowed_actions`; it does not own lifecycle policy.

### FastAPI API

- Request/response validation
- Principal, tenant and role context
- Application transaction boundaries
- Registry and governance commands
- Deployment intent and idempotency
- Query APIs
- Consistent error envelope

### Domain/application services

- Validation-before-approval rule
- Production approval rule
- Retry classification
- Rollback target validation
- Promotion conflict checks
- Monitoring status calculation

### PostgreSQL

- Source of truth for registry and governance
- Deployment desired/observed state
- Environment slots
- Attempts and append-only events
- Idempotency records
- Durable jobs
- Demonstration metric data

### Deployment worker

- Claims durable jobs with `FOR UPDATE SKIP LOCKED`
- Executes preflight validation
- Calls runtime adapter using stable operation ID
- Classifies failures
- Updates active environment slot
- Preserves attempt history

### Reconciler

- Scans uncertain deployments
- Queries runtime by external operation ID
- Repairs internal state after partial failure
- Avoids blind duplicate deployment

### Runtime adapter

A protocol isolates runtime-specific operations:

```python
validate(manifest)
deploy(manifest, operation_id)
get_status(operation_id)
rollback(target, operation_id)
```

The assignment implements a deterministic fake adapter; production adapters can target KServe, SageMaker, Triton or Azure ML.

## Domain model

```mermaid
erDiagram
    MODEL ||--o{ MODEL_VERSION : contains
    MODEL_VERSION ||--o{ APPROVAL : has
    MODEL ||--o{ ENVIRONMENT_SLOT : owns
    MODEL ||--o{ DEPLOYMENT : has
    MODEL_VERSION ||--o{ DEPLOYMENT : deploys
    DEPLOYMENT ||--o{ DEPLOYMENT_ATTEMPT : retries
    DEPLOYMENT ||--o{ DEPLOYMENT_EVENT : records
    DEPLOYMENT ||--o{ DEPLOYMENT_JOB : executes
    MODEL ||--o{ MODEL_METRIC : reports
```

Validation, approval and lifecycle are separate dimensions:

```text
Validation: PENDING | PASSED | FAILED
Approval:   PENDING | APPROVED | REJECTED | REVOKED
Lifecycle:  DRAFT | STAGING | PRODUCTION | ARCHIVED
```

This avoids contradictory states created by treating `APPROVED` as both a lifecycle stage and a governance decision.

## Key workflow: deployment request

```mermaid
sequenceDiagram
    participant UI as Angular
    participant API as FastAPI
    participant DB as PostgreSQL
    participant W as Worker
    participant RT as Runtime

    UI->>API: POST /deployments + Idempotency-Key
    API->>DB: lock environment slot
    API->>DB: validate policy
    API->>DB: insert deployment + event + job + idempotency
    DB-->>API: commit
    API-->>UI: 202 REQUESTED
    W->>DB: claim job SKIP LOCKED
    W->>DB: persist operation ID and DEPLOYING
    W->>RT: deploy(operation_id)
    RT-->>W: status
    W->>DB: update attempt, deployment, event and slot
    UI->>API: poll deployment status
```

## Key workflow: external success/internal failure

```mermaid
sequenceDiagram
    participant W as Worker
    participant DB as PostgreSQL
    participant RT as Runtime
    participant R as Reconciler

    W->>DB: persist stable operation_id
    W->>RT: deploy(operation_id)
    RT-->>W: SUCCEEDED
    W-xDB: status update fails
    R->>DB: find stale DEPLOYING
    R->>RT: get_status(operation_id)
    RT-->>R: SUCCEEDED
    R->>DB: repair deployment and active slot
```

The consistency model is **at-least-once processing plus idempotent side effects and reconciliation**.

## Concurrency

The environment slot is the serialization point for `(tenant, model, environment)`.

1. API opens a transaction.
2. It selects the slot `FOR UPDATE`.
3. If `pending_deployment_id` is populated, it returns conflict.
4. It writes the pending deployment and commits.

PostgreSQL workers claim jobs with `SKIP LOCKED`, allowing multiple worker replicas without duplicate job ownership. Database uniqueness constraints protect model/version and idempotency boundaries.

## Reliability and failure classification

| Failure | Classification | Retry |
|---|---|---|
| Runtime timeout/network | `TRANSIENT_RUNTIME` | Yes |
| Temporary internal write failure | `INTERNAL` / reconciliation | Yes/reconcile |
| Not approved for Production | `POLICY_VIOLATION` | No until condition changes |
| Invalid artifact URI/digest | `INVALID_ARTIFACT` | No |
| Concurrent promotion | `CONFLICT` | Retry after current operation finishes |

Retries add `DeploymentAttempt` records rather than overwriting prior evidence.

## Rollback safety

Rollback is a new operation, not a field mutation. The policy requires:

- Source deployment is the active successful Production deployment
- Target is a prior successful deployment for the same model/environment
- Target artifact remains available and verifiable
- Validation/approval policy remains satisfied or an audited emergency override exists
- No conflicting promotion is pending

Production evolution adds compatibility checks, canary traffic, health gates and two-person approval.

## Security

### Demonstration

Development headers carry user, tenant and roles to keep the assignment self-contained.

### Production

- OIDC authorization-code flow with PKCE
- API validates signature, issuer, audience and expiry
- Tenant and role claims become immutable request context
- PostgreSQL row-level security provides defense in depth
- Runtime credentials use workload identity/service accounts
- Secrets live in a managed secret store
- Production operator and approver separation can enforce four-eyes governance

Tenant ID scopes tables, idempotency, jobs, runtime names, object paths and cache keys.

## Observability

### Logs

JSON logs include service, level, correlation ID, tenant, model, deployment, attempt and duration where applicable. Tokens, secrets and sensitive payloads are excluded.

### Metrics to expose in production

- HTTP request count/duration/error rate
- Deployment request and completion count
- Deployment duration by environment/runtime
- Failure count by low-cardinality failure class
- Retry and reconciliation count
- Pending job count and oldest job age
- Worker heartbeat
- Runtime adapter latency

Deployment ID should not be a Prometheus label because it creates unbounded cardinality.

### Health

- Liveness: process is alive
- Readiness: database reachable and schema compatible
- Worker: heartbeat/job-claim ability in production

OpenTelemetry spans should propagate correlation and trace context through API, job and runtime adapter.

## Scaling from 100 to 10,000 models

Ten thousand model records are not inherently large for PostgreSQL. Scaling risks are deployment events and telemetry.

### Control-plane scale

- Stateless API replicas
- Multiple worker replicas
- Indexed tenant/model/environment/status queries
- Cursor pagination for large changing lists
- Summary projections for inventory
- Connection pooling
- Event table partitioning when volume requires
- Read caching only after measuring query pressure

### Telemetry scale

Raw inference events do not belong in the transactional database. Evolution:

```text
Runtime → telemetry collector/stream → time-series or analytical store
→ hourly/daily rollups → monitoring API
```

Use Prometheus for operational metrics, ClickHouse/Timescale for analytical time series and object storage for long-term raw evidence.

## Kubernetes production view

`infra/k8s/control-plane.yaml` shows:

- Three API and worker replicas
- Readiness/liveness
- HPA and PDB
- Service accounts and secret/config separation
- Default-deny network policy

Managed PostgreSQL is intentionally external to the Kubernetes manifest. Schema migration runs as a deployment pipeline job before application rollout.

## Zero-downtime schema migration

Use expand-and-contract:

1. Add nullable/new structures in a backward-compatible migration.
2. Deploy code that can read old and new representations.
3. Backfill in bounded batches.
4. Switch writes and verify.
5. Make constraints stricter after data validation.
6. Remove old columns only in a later release.

Never combine destructive schema change and dependent application rollout in one irreversible step.

## Trade-offs and rejected alternatives

### Microservices rejected for MVP

Registry, approval and deployment are transactionally related and owned by one small team. Early microservices add network failure, distributed tracing, API versioning and consistency burden without current independent-scale demand.

### FastAPI background tasks rejected

They are process-local and can be lost during restart. They do not provide durable ownership, retry history or multi-replica safety.

### Redis/Celery not selected initially

A broker is reasonable at higher workflow volume, but creates a dual-write problem unless paired with an outbox. Database jobs give one atomic write path and lower operational cost.

### PostgreSQL metrics accepted only for demo

The supplied data is small. Production raw telemetry is separated into a time-series/analytical system.
