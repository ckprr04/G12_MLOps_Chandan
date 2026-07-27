# Known Limitations and Deliberate Scope Boundaries

## Implemented as demonstration rather than production integration

### Authentication

The UI sends development identity/role headers. A production release must replace this with OIDC/PKCE and signed JWT validation. Development headers must be disabled outside demo/test environments.

### Model runtime

A deterministic in-process fake runtime demonstrates idempotent operation IDs, transient failure and reconciliation. Real runtime adapters require target-platform authentication, deployment manifest mapping, status/cancellation semantics and health gates.

### Metrics storage

PostgreSQL stores the supplied aggregated CSV for simplicity. It is not proposed as the raw production inference-event store. Future-dated synthetic records are retained as source evidence but excluded from current monitoring responses until their timestamp is reached.

### Worker scheduling

The durable job table supports claim and completion. Production hardening should add backoff scheduling, leases/heartbeats, dead-letter state, cancellation and alerts for oldest pending jobs.

### PostgreSQL concurrency verification

Backend tests execute against SQLite for portability. The application has been run against PostgreSQL through Docker Compose, but CI/production hardening should add Testcontainers PostgreSQL tests for `SKIP LOCKED`, transaction isolation and concurrent idempotency.

### Frontend reproducibility

The complete fixed-v2 Angular application and Docker Compose stack were successfully built and run on Windows Docker Desktop with WSL 2. A `package-lock.json` is not included because it could not be generated in this execution environment. Generate and commit it before a long-lived production repository release, then replace `npm install` with `npm ci` in Docker and CI.

## Supplied data inconsistencies

The assignment data files are non-normalized:

- Metrics contain `valve-health-model`, absent from registry JSON.
- Metrics contain `compressor-anomaly-detector` version 2.0.0, absent from registry JSON.
- Deployment events reference valve version 3.0.0, absent from registry JSON.
- Monitoring data extends through July 30, 2026.
- Mandatory monitoring fields are not all present in the CSV.

The importer preserves the original files and creates explicit supplemental registry records. Valve 3.0.0 is seeded as `DRAFT` because its supplied Staging deployment failed. `last_successful_inference_at` remains a demo-derived field and is presented in the UI as a derived last successful inference timestamp.

## Scope not implemented

- Model training or feature store
- Real inference routing
- Canary traffic shifting
- Automated policy engine
- Cross-region disaster recovery
- Raw telemetry streaming
- Managed secret store
- Full audit immutability/WORM storage
- UI forms for every administrative operation

## Why these limitations are acceptable

The assignment prioritizes a complete vertical slice and architectural judgment within a short time box. The implementation demonstrates the hard control-plane semantics while documenting the production path rather than adding unverified infrastructure.
