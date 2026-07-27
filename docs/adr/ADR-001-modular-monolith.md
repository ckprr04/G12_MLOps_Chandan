# ADR-001: Modular Monolith with Separate API and Worker Processes

## Status

Accepted

## Context

The product needs registry, governance, deployment and monitoring capabilities. The assignment is time-boxed and initially owned by a small team. Registry, approval and deployment share transactionally related data and invariants, but long-running deployment work must scale independently from HTTP traffic.

## Decision

Use one Python codebase organized into API, application/domain, infrastructure and worker modules. Deploy the same image as two process types:

- Stateless FastAPI API
- Independently scalable deployment/reconciliation worker

Angular remains a separately built web application. PostgreSQL is the system of record.

## Alternatives considered

### Multiple microservices

Rejected for the initial release. It would introduce distributed transactions, API versioning, network failure, duplicated deployment pipelines and tracing requirements before independent ownership or scale demands them.

### Single synchronous application process

Rejected because deployment is long-running and process-local work is lost on restart.

### Serverless functions

Viable for some workflows, but runtime duration, local development complexity, vendor coupling and orchestration semantics are unnecessary for the assignment baseline.

## Consequences

### Positive

- Fast vertical-slice delivery
- One domain model and transaction boundary
- Lower operational burden
- API and worker scale independently
- Clear module seams support later extraction

### Negative

- All backend modules share a release cadence
- Database remains a shared coupling point
- Team discipline is required to preserve boundaries

## Follow-up actions

- Track module ownership and dependency direction
- Extract telemetry ingestion first if volume requires
- Extract runtime adapter workers when runtimes require independent release/security boundaries
- Revisit service decomposition when team topology or scaling evidence justifies it
