# Interview and Demonstration Guide

## Two-minute architecture narrative

“This product is an MLOps control plane, not an inference data plane. I selected a modular monolith because registry, governance and deployment are transactionally related and initially owned by one small team. FastAPI and the deployment worker are separate processes, so HTTP and workflow capacity scale independently.

A deployment request locks the tenant-model-environment slot, validates policy, and atomically writes deployment intent, audit event, idempotency record and a durable PostgreSQL job. The API returns 202. Workers claim jobs using `SKIP LOCKED`, persist a stable external operation ID, call a runtime adapter and update the active slot after success.

The consistency model is at-least-once, not exactly-once. If the runtime succeeds but the database update fails, reconciliation queries the runtime by operation ID and repairs internal state without blind redeployment. Failures are classified so runtime timeouts are retryable, while approval violations are not. Rollback is a new audited deployment to a previous known-good version.

Angular is intentionally thin: it consumes stable DTOs and backend-calculated allowed actions. Raw telemetry is separated from the control-plane database in the production architecture.”

## Five-to-eight minute demo

1. Start with `docker compose up --build`.
2. Open model inventory and show supplied models/health.
3. Open an unapproved version and explain why Production action is unavailable.
4. Register/validate/approve a demo version through API or UI.
5. Request a Staging deployment with one simulated timeout.
6. Show `REQUESTED → VALIDATING → DEPLOYING → FAILED` timeline.
7. Explain `TRANSIENT_RUNTIME`, retryability and preserved attempt one.
8. Retry and show attempt two succeeds.
9. Open monitoring and explain threshold-derived health.
10. Show a Production deployment with a previous known-good version.
11. Request rollback and show a new rollback deployment.
12. Run backend tests and point to reconciliation test.
13. Close with ADRs, risk register and roadmap.

## Questions and strong answers

### Why not Celery/Kafka?

“The first requirement is atomic persistence of deployment intent and work. A direct database-plus-broker write creates a dual-write failure unless I add an outbox. At this expected control-plane volume, a PostgreSQL job table gives a simpler atomic path. I documented outbox plus broker as the evolution when throughput or fan-out justifies it.”

### Is PostgreSQL a queue anti-pattern?

“It can be if used for high-volume streaming. Here deployment commands are low-to-moderate volume, require strong transaction coupling and benefit from database locking. I monitor job age and would migrate to an outbox/broker when measured load crosses the operational boundary.”

### How do you prevent duplicate deployments?

“Two layers: database idempotency maps a tenant-scoped key and canonical request hash to one deployment; the runtime receives a stable operation ID and must treat repeated calls idempotently. This handles both duplicate HTTP requests and worker retries.”

### How do you prevent conflicting Production versions?

“The environment slot is locked per tenant, model and environment. Only one pending deployment can occupy it. The active pointer changes only after success.”

### What if runtime succeeds and DB fails?

“The operation ID is persisted before the external call. The deployment remains uncertain. Reconciliation asks the runtime for the observed status and repairs internal state. I do not claim distributed exactly-once.”

### Why separate approval from lifecycle?

“Approval is a governance decision; lifecycle is where a version is used; validation is technical evidence. Combining them creates contradictory states and makes revocation/audit difficult.”

### What makes rollback safe?

“It must target a previous successful deployment, verify artifact identity and compatibility, satisfy governance or an audited emergency override, and execute as a new deployment. The old deployment is marked rolled back only after restoration succeeds.”

### How does it scale to 10,000 models?

“Ten thousand registry rows are small for indexed PostgreSQL. I scale stateless APIs and workers, paginate queries and partition high-volume events. The larger issue is telemetry, which moves to a time-series/analytical path with rollups and retention.”

### Why is Angular not using NgRx?

“The application state is mostly server-owned and feature-local. Services, signals and RxJS provide sufficient determinism with lower ceremony. I would adopt a store when cross-feature state, offline mutation queues or complex optimistic workflows justify it.”

### What would you build next?

“Enterprise identity and tenant RLS, a real runtime adapter, artifact signature checks, PostgreSQL concurrency tests, OpenTelemetry/Prometheus, dead-letter handling and canary health gates—before adding broad feature scope.”

## Product manager framing

Do not present every feature equally. Emphasize three user outcomes:

1. Prevent unsafe Production change.
2. Recover from failure without losing truth.
3. Give operators one auditable view of what is active and healthy.

## Technical lead framing

Explain how you reduced delivery risk:

- Protected the critical vertical slice
- Defined API/state model before parallel work
- Used ADRs for disputed decisions
- Prioritized failure-path tests over cosmetic breadth
- Separated assignment scope from production evolution
- Made ownership and release gates explicit
