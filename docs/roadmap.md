# Roadmap

## Horizon 0 — assignment release

### Goal

Demonstrate a complete, reliable and reviewable MLOps control-plane slice.

### Capabilities

- Registry and version metadata
- Validation and approval
- Async deployment worker
- Idempotency and promotion locking
- Failure classification, retry and reconciliation
- Rollback
- Monitoring dashboard
- Angular operational UI
- Tests, migration, Compose, CI and leadership artifacts

### Exit criteria

All mandatory acceptance scenarios are demonstrable and critical tests pass.

## Horizon 1 — 4–8 week production pilot

### Identity and governance

- Enterprise OIDC/PKCE
- JWT issuer/audience/signature validation
- Tenant row-level security
- Four-eyes approval and emergency override
- Configurable environment policies

### Runtime integration

- First real adapter, selected by product context
- Artifact digest/signature validation
- Runtime status polling and cancellation
- Deployment timeout and retry schedule
- Canary/blue-green traffic controls

### Observability

- OpenTelemetry traces
- Prometheus metrics and Grafana dashboard
- Worker heartbeat and job-age alerts
- Centralized structured logs
- Audit retention policy

### Reliability

- PostgreSQL integration tests with concurrent workers
- Dead-letter workflow
- Backup/restore rehearsal
- SLOs and incident runbook

## Horizon 2 — 2–4 quarter platform scale

### Workflow platform

- Transactional outbox publisher
- SQS/Kafka/RabbitMQ based specialized worker pools
- Workflow cancellation and compensation
- Policy-as-code via OPA or equivalent
- Scheduled drift and validation jobs

### Telemetry platform

- Streaming ingestion
- ClickHouse/Timescale analytical storage
- Object-storage archive
- Downsampling and rollups
- Alert rule management

### Product capabilities

- Multi-plant rollout waves
- Model cards and lineage
- Automated evaluation gates
- Schema/feature compatibility registry
- Change calendar and maintenance windows
- Integrations with Jira/ServiceNow/Slack

## Horizon 3 — enterprise platform

- Multi-region control plane
- Regional data residency
- Disaster recovery objectives
- Runtime plugin marketplace
- Cost attribution and quotas
- Federated governance
- Advanced canary analysis
- Automated rollback based on approved guardrails

## Sequencing rationale

Identity, runtime truth and observability precede feature breadth because they determine whether the system is safe to operate. A broker and microservice extraction occur only after workflow volume, team ownership or independent deployment needs justify the added complexity.
