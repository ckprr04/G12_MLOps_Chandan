# Evaluation Scorecard Traceability

## Architecture and design — 25%

| Evaluator expectation | Evidence |
|---|---|
| Modular architecture | `backend/app` layers, ADR-001, architecture document |
| Sync/async rationale | Deployment returns 202; worker and ADR-002 |
| Scale to thousands | Architecture scaling section and telemetry separation |
| Persistence/queue/concurrency | SQLAlchemy models, durable jobs, slot locking, idempotency |
| Kubernetes view | `infra/k8s/control-plane.yaml` |
| Trade-offs | Architecture and three ADRs |
| External success/internal failure | Stable operation ID and reconciler test |
| Multiple runtimes | Runtime adapter protocol |
| Multi-tenancy | Tenant-scoped records and production RLS design |
| Zero-downtime migrations | Expand/contract strategy and Alembic |

## Python backend engineering — 15%

| Expectation | Evidence |
|---|---|
| Typed API | Pydantic schemas and FastAPI response models |
| Validation | Request constraints and domain policy |
| Persistence | PostgreSQL/SQLAlchemy and migration |
| Consistent errors | Shared `AppError` envelope and correlation ID |
| Structure | Routes, services, domain, infrastructure and worker modules |
| Health/API docs | `/health`, `/health/live`, `/health/ready`, OpenAPI |

## MLOps implementation — 15%

| Expectation | Evidence |
|---|---|
| Registry/versioning | Models and version endpoints |
| Approval/promotion | Validation and approval commands; Production gate |
| Deployment | Durable async worker and environment slot |
| Monitoring | Mandatory metrics and status summary |
| Retry | Failure classification and attempt history |
| Rollback | Previous-known-good audited operation |
| Audit | Deployment events and approval history |

## Angular implementation — 10%

| Expectation | Evidence |
|---|---|
| Inventory/search | `ModelListComponent` |
| Version details/actions | `ModelDetailComponent` |
| Deployment/polling/timeline | Deployment components and RxJS polling |
| Monitoring | `MonitoringComponent` |
| UI states | Loading, empty, error and success templates |
| Backend isolation | API service/contracts and backend `allowed_actions` |

## TDD and code quality — 15%

| Expectation | Evidence |
|---|---|
| Domain rules | Registry tests and policy functions |
| API errors/idempotency | Deployment tests |
| Integration workflow | Actual worker invoked in tests |
| Failure path | Timeout and uncertain-success reconciliation tests |
| Rollback | End-to-end rollback test |
| Angular tests | Inventory empty state and terminal polling specs |

## Packaging, CI and operability — 10%

| Expectation | Evidence |
|---|---|
| One-command startup | `docker-compose.yml` |
| Database migration | Alembic initial schema and migrate service |
| Seed data | Idempotent seed service |
| Health checks | DB/API/frontend/worker checks |
| CI | Backend, frontend and container jobs |
| Logs/correlation | JSON logging and middleware |

## Technical leadership — 10%

| Expectation | Evidence |
|---|---|
| Two ADRs | Three ADRs supplied |
| Delivery plan | `delivery-plan.md` |
| Risk register | `risk-register.md` |
| Roadmap | `roadmap.md` |
| Code-review checklist | `code-review-checklist.md` |
| Production-readiness checklist | `production-readiness-checklist.md` |
| Product thinking | PRD, personas, outcomes, KPIs and backlog |
