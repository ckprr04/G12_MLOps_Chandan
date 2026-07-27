# ADR-002: PostgreSQL-Backed Durable Jobs for Deployment Workflow

## Status

Accepted

## Context

Deployment requests must be asynchronous, durable, retryable and auditable. The API must not acknowledge work that can disappear after process restart. Writing to a database and a separate message broker creates a dual-write consistency problem unless a transactional outbox is added.

## Decision

Persist the deployment, first event, idempotency record and job row in one PostgreSQL transaction. Workers claim available rows using `SELECT ... FOR UPDATE SKIP LOCKED` and process them at least once.

External runtime calls use stable operation IDs, and reconciliation queries runtime state when internal completion is uncertain.

## Alternatives considered

### FastAPI BackgroundTasks

Rejected because tasks are process-local, not durable and unsafe across replicas/restarts.

### Celery with Redis/RabbitMQ

A valid later option, but an initial direct database-plus-broker write risks acknowledged deployment without a queued job or queued job without committed domain state. Adding an outbox is more infrastructure than required for current throughput.

### Kafka/SQS with transactional outbox

Preferred future evolution at higher event volume or when specialized consumers emerge. Not required for the assignment's control-plane load.

### Workflow engine

Temporal or cloud workflow orchestration can provide strong operational semantics, but adds platform dependency and learning/operating cost not justified for the MVP.

## Consequences

### Positive

- Atomic command and job creation
- Minimal local infrastructure
- Multi-worker claiming
- Straightforward audit and retry history
- Easy demonstration of consistency reasoning

### Negative

- Polling adds database load
- Job throughput is bounded by PostgreSQL
- Scheduling, backoff and dead-letter features must be implemented
- SQLite cannot fully validate PostgreSQL locking semantics

## Follow-up actions

- Add PostgreSQL concurrency integration tests
- Expose oldest-job-age and pending-job metrics
- Add backoff, dead-letter and heartbeat fields
- Introduce a transactional outbox and broker when measured load or fan-out justifies it
