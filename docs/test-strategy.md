# Test Strategy

## Quality objective

Testing is risk-based. The highest-value tests prove business invariants, transaction boundaries, concurrency behavior and recovery from partial failure. Line coverage is a supporting measure, not the primary goal.

## Test pyramid

| Layer | Purpose | Examples |
|---|---|---|
| Domain/unit | Fast policy feedback | Approval gate, retry class, rollback rule, monitoring thresholds |
| API | Contract and errors | 201/202/409/422, role checks, error envelope, idempotency |
| Integration | Persistence/workflow correctness | Worker claims, attempts, slot updates, reconciliation |
| Angular component | Operational UX states | Loading, empty, error, terminal polling, allowed actions |
| End-to-end | User outcome | Register → validate → approve → deploy → monitor → rollback |

## Unit tests

Required domain cases:

- Validation must pass before approval
- Archived version cannot receive ordinary approval or deployment
- Production requires approval
- Staging requires validation but not Production approval
- Runtime timeout is retryable
- Policy violation is not retryable
- Successful deployment cannot be retried
- Rollback target must be known-good
- Monitoring threshold precedence: critical over warning

## API tests

- Create, list and retrieve model
- Duplicate model/version conflict
- Missing model/version returns 404
- Validation errors use the shared error envelope
- Missing Production role returns 403
- Deployment returns 202
- Same idempotency key and payload returns same ID
- Same key and different payload returns 409
- Correlation ID is returned
- Pagination and filters work

## Integration tests

The repository includes integration-style tests using a real SQLAlchemy database and the actual worker service.

Critical implemented scenarios:

1. Approved asynchronous deployment reaches `SUCCEEDED`.
2. Deterministic runtime timeout creates a retryable first attempt.
3. Retry creates attempt two and succeeds.
4. External runtime success plus simulated internal write failure leaves uncertain state.
5. Reconciler queries by stable operation ID and repairs state.
6. Two successful Production deployments create a rollback target.
7. Rollback creates a new deployment and marks the replaced one `ROLLED_BACK` after success.

Production CI should add PostgreSQL Testcontainers to validate `SKIP LOCKED`, isolation and constraint behavior against the target engine rather than relying only on SQLite compatibility.

## Concurrency tests to add for production pilot

- Two simultaneous Production promotions: exactly one receives the slot, one receives conflict
- Multiple workers: one job is claimed once
- Worker crash after operation ID persistence: next worker resumes without duplicate runtime operation
- Idempotency requests under concurrent arrival: one resource is created
- Rollback races with new promotion: one wins according to slot lock

## Angular tests

Component tests should verify:

- Inventory loading, empty, data and error states
- Correlation ID rendering
- Backend `allowed_actions` control button visibility
- Deployment polls while nonterminal and stops at terminal state
- Retry restarts polling
- Version action updates local state
- Monitoring summary handles missing metric data

## End-to-end acceptance scenario

```text
Register model
→ register version 1.0.0 and 2.0.0
→ validate 1.0.0
→ approve 1.0.0
→ reject Production deployment of unapproved 2.0.0
→ deploy 1.0.0 to Production
→ observe monitoring
→ approve/deploy 2.0.0
→ roll back to 1.0.0
→ inspect timeline and attempts
```

## Test data

- Supplied files are retained unchanged under `data/`.
- The seed importer creates explicit supplemental registry records for metric/event references missing from the supplied registry.
- Failure simulation is deterministic and restricted to demonstration/test usage.
- Tests generate unique model IDs and do not depend on execution order.

## CI gates

Backend:

- Ruff
- Python bytecode compilation/type-aware FastAPI schema validation
- Pytest
- Coverage threshold
- Alembic upgrade against empty database

Frontend:

- Dependency installation
- Strict Angular production build
- Headless component tests

Packaging:

- Docker Compose validation
- Backend/worker/frontend image build

## Coverage policy

Initial assignment threshold: 75% backend statement coverage, with mandatory coverage of every Production policy branch. A higher percentage is not valuable if concurrency and failure paths remain untested.

## Limitations

The current execution environment verified the backend test suite. The Angular project is fully supplied, but frontend dependency installation/build requires registry access and should be run in CI or a normal development environment.
