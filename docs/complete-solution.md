# Complete G12 Solution Blueprint

## Product manager view

### Product

Industrial MLOps Control Plane: one governed operational system for model registration, approval, environment promotion, deployment recovery, rollback and health visibility.

### Primary customer problem

Teams currently lack a reliable source of truth connecting model versions, governance decisions, active runtime state, failure remediation and monitoring.

### MVP value proposition

- Prevent unapproved Production changes
- Reduce failed-deployment recovery time
- Make every operational action auditable
- Give model and plant teams a shared view of active version and health

### MVP boundaries

The product owns control-plane metadata and workflows. It does not train models or serve inference. Managed identity, a real model-serving platform and high-volume telemetry are production integrations, not assignment infrastructure.

### Success measures

- Zero duplicate external side effects for an idempotent command
- 100% Production promotion policy evaluation
- 100% deployment transition audit coverage
- Recovery of uncertain external success without redeployment
- Operator sees retryability and correlation evidence in one screen

## Architect view

### Chosen architecture

A modular monolith is deployed as independently scalable API and worker processes. PostgreSQL stores authoritative control-plane state and durable jobs. Angular provides the operator experience. Runtime adapters isolate serving technologies. Reconciliation aligns internal desired state with external observed state.

### Core reliability model

```text
Atomic DB intent + at-least-once worker
+ idempotent external operation ID
+ desired/observed state reconciliation
```

### Principal invariants

1. Validation passes before approval.
2. Production deployment requires approval and role authorization.
3. One pending deployment exists per tenant/model/environment.
4. Same idempotency key and payload maps to one command result.
5. Retry is permitted only for classified retryable failures.
6. Rollback targets a prior successful deployment and executes as a new operation.
7. Audit evidence is append-only.
8. Tenant context scopes every business operation.

### Scale path

- API and workers scale horizontally.
- PostgreSQL indexes and pagination support the registry.
- Event history partitions as volume grows.
- A transactional outbox and broker replace DB polling when workflow throughput/fan-out justifies it.
- Raw telemetry moves to streaming plus time-series/analytical storage.

## Technical lead view

### Delivery approach

- Contract/state-machine design before parallel implementation
- First complete vertical slice before breadth
- Failure-mode and concurrency review as explicit gates
- Tests target business and distributed-system risks
- ADRs record deliberate trade-offs
- Production roadmap separates real next steps from assignment overengineering

### Team split

- Backend/domain engineer: registry, governance, persistence and APIs
- Workflow/platform engineer: worker, runtime, reliability, packaging and observability
- Frontend engineer: operator journeys and Angular tests
- Technical lead: architecture, integration, risk and acceptance ownership

### Review focus

The highest-risk code is not the model CRUD. It is:

- The transaction creating deployment plus job
- Environment-slot locking
- Idempotency uniqueness and request hashing
- External operation ID persistence before side effect
- Retry attempt preservation
- Reconciliation repair
- Rollback target and active-slot checks

## Implemented solution map

| Requirement | Implementation |
|---|---|
| Register/version | SQLAlchemy models and `/models` APIs |
| Validate/approve | Separate status fields and append-only approval records |
| Deploy asynchronously | PostgreSQL job + separate worker |
| Track history | Deployment events and attempts |
| Failure simulation | Deterministic timeout/internal-write simulation |
| Retry | Failure taxonomy and new attempt |
| Rollback | New rollback deployment to known-good target |
| Idempotency | Tenant/operation/key unique record and canonical hash |
| Monitoring | Metric API, summary thresholds and Angular dashboard |
| UI | Inventory, version actions, deployment polling/timeline, monitoring |
| Tests | Eight executable backend critical-flow tests plus Angular specs |
| Operability | Migrations, Compose, health checks, CI and K8s view |
| Leadership | PRD, ADRs, risks, roadmap, checklists and delivery plan |

## Recommended submission narrative

“This solution is deliberately small enough to run and deep enough to demonstrate control-plane correctness. I prioritized the failure modes that cause real Production incidents—duplicate commands, conflicting promotions, uncertain partial success and unsafe rollback—while documenting the evolution to enterprise identity, real runtime adapters, streaming telemetry and broker-based workflows.”
