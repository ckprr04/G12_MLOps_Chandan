# Industrial MLOps Control Plane — G12 Submission

A production-oriented vertical slice for registering, governing, deploying, monitoring and rolling back industrial machine-learning models.

**Target level:** G12 — Principal Software Engineer / Technical Lead  
**Primary run command:** `docker compose up --build`  
**UI:** `http://localhost:4200`  
**API documentation:** `http://localhost:8000/docs`  
**Health:** `http://localhost:8000/api/v1/health/ready`

## Executive summary

This repository treats the assignment as a **control-plane product**, not a model-training exercise. It demonstrates:

- Model and version registry with separate validation, approval and lifecycle concerns
- Asynchronous deployment using a durable PostgreSQL job table and separate worker
- Production approval gates and environment-scoped promotion locking
- Database-backed idempotency with request-hash conflict detection
- Attempt history, failure classification, retry and safe rollback
- Stable external operation IDs and reconciliation after uncertain partial failure
- Monitoring summaries and threshold-based operational status
- Angular operational views with loading, empty, error and terminal-state handling
- Alembic migrations, Docker Compose, CI, Kubernetes deployment view and leadership artifacts

The architectural baseline is a **modular monolith with independently scalable API and worker processes**. It is intentionally simpler than microservices for the current product/team scale, while preserving boundaries that can be extracted later.

![Architecture](docs/architecture-diagram.png)

## Product outcome

The first release gives reliability and model-governance teams one auditable workflow to answer:

1. Which version is approved?
2. Which version is active in each environment?
3. What happened during deployment?
4. Is a failure safe to retry?
5. Which known-good version can be restored?
6. Is the deployed model operationally healthy?

## Technology stack

| Layer | Choice |
|---|---|
| Web application | Angular, TypeScript, RxJS, standalone components |
| API | Python 3.12, FastAPI, Pydantic |
| Persistence | PostgreSQL 16, SQLAlchemy 2, Alembic |
| Async execution | PostgreSQL durable jobs with `FOR UPDATE SKIP LOCKED` |
| Runtime | Pluggable adapter; deterministic fake runtime implemented |
| Packaging | Docker, Docker Compose, nginx |
| Quality | Pytest, Angular component tests, Ruff, strict compilation and GitHub Actions |
| Production view | Kubernetes deployment, HPA, PDB and network policy examples |

## Run locally

Prerequisites: Docker Desktop or Docker Engine with Compose v2.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

macOS or Linux:

```bash
cp .env.example .env
docker compose up --build
```

See the [complete local run and troubleshooting guide](docs/local-run-guide.md) for Docker, Windows PowerShell, non-Docker development and common port/migration issues.

Compose performs the startup sequence:

```text
PostgreSQL health → Alembic migration → idempotent seed import
→ FastAPI API + deployment worker → Angular/nginx UI
```

The seed importer deliberately reconciles inconsistencies across the supplied registry, event and metric files. See [known limitations](docs/known-limitations.md).

### Run backend without Docker

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e '.[dev]'
export DATABASE_URL=sqlite:///./mlops.db
alembic upgrade head
export SEED_DATA_DIR=../data
python -m app.seed
uvicorn app.main:app --reload
```

In another terminal:

```bash
cd backend
python -m app.workers.deployment_worker
```

### Run the Angular UI without Docker

```bash
cd frontend
npm install
npm start
```

For local Angular development, the included `proxy.conf.json` routes `/api` to FastAPI on port 8000.

## Test commands

```bash
cd backend
pytest --cov=app --cov-report=term-missing
```

```bash
cd frontend
npm install
npm run build
npm run test:ci
```

Critical backend tests cover:

- Approval requires prior validation
- Unapproved Production deployment is rejected
- Duplicate requests return the same deployment
- Reused idempotency key with another payload is rejected
- Asynchronous deployment reaches a terminal state
- Runtime timeout is retryable and retry creates another attempt
- External success/internal persistence failure is reconciled
- Rollback creates a new deployment and marks the replaced deployment rolled back
- Rollback is offered only for the currently active Production deployment
- Archived versions expose no lifecycle actions
- Production actions require both passed validation and approval
- Future-dated synthetic telemetry is excluded from current monitoring views

The final regression suite contains **12 passing backend tests with 83.37% line coverage**.

### Upgrading from an earlier downloaded package

The final package changes seeded lifecycle data. Remove the old PostgreSQL volume before the first run so the corrected seed state is applied:

```powershell
docker compose down -v --remove-orphans
docker compose up --build
```

Without `-v`, Docker correctly preserves the earlier database and the Valve 3.0.0 lifecycle value will not be reseeded.

## Demonstration workflow

A scripted workflow is available:

```bash
./scripts/demo_workflow.sh
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\demo_workflow.ps1
```

A recommended evaluator demo is documented in [interview and demo guide](docs/interview-defense.md).

## Key design decisions

### Durable asynchronous work without premature infrastructure

Deployment intent, initial audit event, idempotency record and worker job are written in one database transaction. Workers claim jobs with row locks. This avoids an API/database/message-broker dual-write problem while remaining sufficient for the expected control-plane throughput.

### At-least-once processing with idempotent side effects

The system does **not** claim exactly-once execution. Each runtime operation has a stable operation ID. A worker retry queries the runtime before repeating work, and a reconciliation loop repairs uncertain internal state.

### Governance is backend-owned

Angular receives `allowed_actions`; it does not duplicate lifecycle rules. Production deployment requires passed validation, approval and the Production operator role.

### Rollback is a new audited operation

Rollback targets a previous successful Production deployment, performs policy checks, creates a new deployment and only marks the replaced deployment `ROLLED_BACK` after restoration succeeds.

## Repository structure

```text
.
├── backend/                    FastAPI, domain services, worker, tests, migrations
├── frontend/                   Angular operational application
├── data/                       Supplied sample data
├── docs/                       Architecture, product and leadership artifacts
├── infra/k8s/                  Production deployment view
├── scripts/                    OpenAPI export and demo workflow
├── .github/workflows/ci.yml    Quality and build gates
├── docker-compose.yml
└── Makefile
```

## Role-level artifacts

- [Local run and troubleshooting guide](docs/local-run-guide.md)
- [Product requirements and backlog](docs/product-requirements.md)
- [Architecture](docs/architecture.md)
- [API design](docs/api-design.md)
- [Test strategy](docs/test-strategy.md)
- [Delivery plan and team split](docs/delivery-plan.md)
- [Risk register](docs/risk-register.md)
- [Near-term and future roadmap](docs/roadmap.md)
- [Code-review checklist](docs/code-review-checklist.md)
- [Production-readiness checklist](docs/production-readiness-checklist.md)
- [Scorecard traceability](docs/scorecard-traceability.md)
- [Verification report](docs/verification-report.md)
- [Final fix verification and risk statement](docs/final-fix-verification.md)
- [ADR-001: modular monolith](docs/adr/ADR-001-modular-monolith.md)
- [ADR-002: durable database jobs](docs/adr/ADR-002-durable-postgres-jobs.md)
- [ADR-003: telemetry storage evolution](docs/adr/ADR-003-monitoring-storage.md)

## Security note

The UI uses explicit development headers for a self-contained demonstration. Production deployment must replace this with enterprise OIDC authorization-code flow with PKCE, signed JWT validation, tenant claims, scoped roles, PostgreSQL row-level security and secret-manager integration.

## Known limitations

This is a focused technical-assignment implementation. The external runtime, enterprise identity provider, distributed telemetry platform and Kubernetes database are represented by interfaces or deployment views rather than provisioned managed services. Details and production evolution are documented in [known limitations](docs/known-limitations.md).
