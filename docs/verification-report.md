# Verification Report

Final regression verification executed on July 26, 2026.

## Passed checks

| Check | Result |
|---|---|
| Python byte-code compilation | PASS |
| Backend test suite | PASS — 12 tests |
| Backend line coverage | PASS — 83.37% (75% gate) |
| Python wheel/package discovery | PASS |
| Fresh Alembic migration | PASS |
| Seed-data import | PASS — 3 models, 8 versions, 3 deployments, 90 metric points |
| Corrected Valve 3.0.0 lifecycle | PASS — DRAFT |
| Seeded API smoke test | PASS |
| Future telemetry filtering | PASS |
| Retry policy for transient timeout | PASS |
| Active-deployment rollback gating | PASS |
| OpenAPI paths and schemas | Unchanged by final correction |
| Docker Compose topology | Unchanged by final correction |

## Browser/runtime evidence

The fixed-v2 baseline successfully completed:

- Docker image builds
- PostgreSQL startup and health check
- Alembic migration
- Seed import
- FastAPI readiness
- Deployment worker startup
- Angular production build
- nginx frontend startup
- Model, deployment, version-detail and monitoring browser views

The final package changes no Compose service, Docker base image, API path or database migration. It adds guarded backend policies, time filtering, corrected seed state and small UI presentation changes.

## Environment boundary

The current execution environment could not access npm dependencies, so the final Angular production build was not independently rerun here. The changed TypeScript files passed syntax-level diagnostics; unresolved-module messages were expected because Angular packages were unavailable.

Run this clean verification on the target laptop:

```powershell
docker compose down -v --remove-orphans
docker compose up --build
```

See [Final Fix Verification](final-fix-verification.md) for the exact correction and risk statement.
