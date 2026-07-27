# Product Requirements Document

## 1. Product vision

Create a trusted operational control plane that lets industrial AI teams move models from registered artifacts to controlled environments with clear governance, auditability, failure recovery and health visibility.

The product is successful when model owners and plant operators no longer depend on spreadsheets, undocumented scripts or direct runtime access to understand or change deployed model state.

## 2. Problem statement

Industrial organizations operate models across plants, teams, runtime technologies and environments. Common risks include:

- Unapproved artifacts reaching Production
- Conflicting promotion attempts
- No authoritative record of active versions
- Runtime and database state becoming inconsistent
- Operators retrying non-retryable failures
- Rollbacks restoring an incompatible or unverified artifact
- Monitoring signals being fragmented from deployment history
- Slow incident response caused by missing correlation and audit data

## 3. Product outcomes

| Outcome | Product measure |
|---|---|
| Safe promotion | 100% of Production requests evaluated by approval policy |
| Duplicate safety | No duplicate external operation for the same idempotency key and payload |
| Operational traceability | Every state transition has actor, timestamp and correlation ID |
| Recoverable partial failure | Uncertain external success is reconciled without blind redeployment |
| Faster incident response | Operator can find failure class, attempt history and allowed action in one view |
| Controlled rollback | Rollback can only target a prior successful deployment |
| Portfolio visibility | Models and monitoring status searchable from one inventory |

## 4. Personas

### Model author

Registers models and immutable version metadata, including artifact, framework, training reference and compatibility contracts.

### Validator

Records technical validation evidence such as schema checks, evaluation thresholds and artifact integrity.

### Approver

Makes a governance decision with reason and evidence reference. Approval history remains append-only.

### Deployment operator

Promotes versions to non-Production environments, reviews deployment progress and retries transient failures.

### Production operator

Controls Production promotion and rollback. This role is intentionally more privileged than standard deployment access.

### Reliability/plant operations analyst

Monitors latency, throughput, errors, quality, drift and availability and correlates health changes with deployed versions.

### Platform administrator

Manages identity integration, tenant policies, runtime adapters, retention and global platform configuration.

## 5. MVP scope

### Must have

- Model and version registration
- Validation and approval workflow
- Searchable model inventory
- Environment-specific asynchronous deployment
- Status timeline and attempt history
- Idempotency and conflicting-promotion prevention
- Failure classification and safe retry
- Previous-known-good rollback
- Monitoring summary and metric history
- Consistent API and UI errors
- Audit timestamps and correlation IDs
- Automated critical-path tests
- One-command packaged environment

### Should have

- Version comparison
- Backend-provided allowed actions
- Seed-data reconciliation warnings
- Kubernetes production view
- Role/tenant context abstraction
- OpenAPI export

### Could have after MVP

- Canary/blue-green traffic policies
- Automated quality gates
- OPA policy integration
- Real KServe/SageMaker/Azure ML adapters
- Enterprise OIDC
- Streaming telemetry and advanced alerting

### Explicit non-goals

- Training models
- Feature-store implementation
- Real-time inference serving through the control-plane API
- Full identity-provider deployment
- High-volume raw inference-event storage in PostgreSQL
- Multi-region active-active control plane in the assignment scope

## 6. User journeys

### Journey A — controlled Production promotion

1. Model author registers version 2.0.0.
2. Validator marks validation passed with evidence.
3. Approver records approval.
4. Production operator requests deployment with idempotency key.
5. API persists intent and asynchronous job.
6. Worker validates runtime manifest and deploys.
7. UI polls status and shows timeline.
8. Environment slot points to the new active deployment after success.

### Journey B — unapproved Production attempt

1. Operator selects an unapproved version.
2. Backend policy returns `VERSION_NOT_APPROVED`.
3. UI shows the business error and correlation ID.
4. No external deployment side effect occurs.

### Journey C — transient failure and retry

1. Runtime times out.
2. Deployment becomes `FAILED` with `TRANSIENT_RUNTIME` and `retryable=true`.
3. UI offers Retry because the backend returns `allowed_actions=[RETRY]`.
4. Retry creates attempt two and preserves attempt one.
5. Deployment succeeds without losing audit history.

### Journey D — uncertain partial failure

1. Runtime accepts and completes deployment.
2. Internal state update fails.
3. Deployment remains `DEPLOYING` with stored external operation ID.
4. Reconciler queries runtime state.
5. Internal status and active slot are repaired without another deployment call.

### Journey E — safe rollback

1. Current Production deployment is unhealthy.
2. Operator requests rollback.
3. Platform finds the previous successful Production deployment.
4. Artifact and approval policy are rechecked.
5. A new rollback deployment is executed.
6. Only after success is the replaced deployment marked `ROLLED_BACK`.

## 7. Functional acceptance criteria

| ID | Acceptance criterion |
|---|---|
| AC-01 | Model and two versions can be registered and retrieved |
| AC-02 | Approval fails until validation has passed |
| AC-03 | Unapproved version cannot be deployed to Production |
| AC-04 | Approved version deployment returns HTTP 202 and progresses asynchronously |
| AC-05 | Duplicate request with same idempotency key and payload returns the original deployment |
| AC-06 | Same idempotency key with different payload returns conflict |
| AC-07 | Retry is available only for retryable failure classes |
| AC-08 | Rollback targets a previous successful Production deployment |
| AC-09 | Monitoring displays all mandatory measures plus status and last successful inference |
| AC-10 | UI renders loading, empty, error and successful states |
| AC-11 | Audit timeline identifies actor, state change and correlation ID |
| AC-12 | Critical workflows are verified by automated tests |

## 8. Non-functional requirements

### Reliability

- Deployment request and durable job creation are atomic.
- External commands are idempotent by operation ID.
- Worker processing is at-least-once.
- Reconciliation repairs uncertain outcomes.

### Security

- Tenant and identity context derive from validated credentials in Production.
- Authorization is backend-enforced.
- Production operations require elevated roles.
- Secrets are not stored in source control or logs.

### Performance

- Model inventory is paginated.
- API list responses use summary projections in future scaling.
- Long-running operations never hold HTTP connections.

### Operability

- Liveness and readiness are separate.
- Logs are structured and correlation-aware.
- Worker job age and deployment duration should be observable.

### Maintainability

- Domain policy is separated from routes.
- Runtime integration uses an adapter contract.
- Angular consumes stable DTOs and backend-provided actions.

## 9. Product KPIs and SLO candidates

| Measure | Initial target |
|---|---:|
| Control-plane API availability | 99.9% monthly |
| Deployment request acknowledgement p95 | < 500 ms |
| Reconciliation detection | < 5 minutes in Production design |
| Duplicate external side effects | 0 |
| Deployment audit completeness | 100% |
| Unauthorized Production changes | 0 |
| Median operator time to identify retryability | < 2 minutes |

These are proposed targets requiring validation with operational stakeholders, not hard-coded universal guarantees.

## 10. Prioritized backlog

### P0 — submission/release blocker

- Registry, versions and persistence
- Validation/approval gates
- Durable deployment worker
- Idempotency and slot locking
- Retry/rollback
- Angular inventory/deployment/monitoring
- Critical tests and packaging

### P1 — production pilot

- Enterprise OIDC and tenant RLS
- Runtime adapter for target serving platform
- OpenTelemetry and Prometheus dashboards
- Dead-letter/retry scheduling
- Canary deployment and health gate
- Artifact signing/checksum enforcement

### P2 — scale platform

- Event broker and specialized worker pools
- Policy engine
- ClickHouse/Timescale telemetry path
- Multi-plant rollout waves
- Automated drift workflows
- Disaster recovery and regional failover

## 11. Release decision

The assignment release is acceptable when all P0 acceptance scenarios pass, `docker compose up --build` starts the stack, no secret is committed, critical tests pass and known limitations are explicitly documented.
