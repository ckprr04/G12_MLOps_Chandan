# Risk Register

Scoring: probability and impact are Low/Medium/High. Owner is the accountable role for mitigation.

| ID | Risk | Probability | Impact | Owner | Mitigation | Trigger/contingency |
|---|---|---|---|---|---|---|
| R-01 | Scope expands into full MLOps ecosystem | High | High | Product/Tech Lead | P0 vertical slice and explicit non-goals | Freeze P1/P2 and protect tests/packaging time |
| R-02 | Runtime succeeds but DB update fails | Medium | High | Workflow Lead | Stable operation ID, observed state, reconciler | Query runtime and repair; never blindly redeploy |
| R-03 | Duplicate Production side effect | Medium | High | Backend Lead | DB idempotency + runtime idempotency | Block duplicate key; reconcile existing operation |
| R-04 | Conflicting promotions | Medium | High | Backend Lead | Environment-slot row lock and pending marker | Return 409; operator retries after terminal state |
| R-05 | Unsafe rollback target | Medium | High | Tech Lead | Prior-success rule, artifact/approval/compatibility checks | Require manual emergency override and audit |
| R-06 | Non-retryable failure repeatedly retried | Medium | Medium | Workflow Lead | Failure taxonomy and backend allowed actions | Disable retry and explain remediation condition |
| R-07 | Seed files reference missing models/versions | High | Medium | Backend Lead | Validating importer and explicit supplements | Emit warnings; document normalized demo records |
| R-08 | Synthetic future metrics distort freshness | High | Medium | Product Lead | Demo clock/explicit synthetic-data note | Do not infer production freshness from sample dates |
| R-09 | Angular duplicates lifecycle policy | Medium | High | Frontend Lead | Backend `allowed_actions` | Remove duplicated rules during review |
| R-10 | PostgreSQL used for raw high-volume telemetry | Medium | High | Architect | Separate control plane and telemetry evolution | Move raw events to stream/time-series store |
| R-11 | Microservices overcomplicate assignment | Medium | Medium | Architect | Modular monolith ADR | Extract only with clear ownership/scale signal |
| R-12 | Evaluator cannot start repository | Medium | High | Platform Lead | One-command Compose, health checks, clean-clone rehearsal | Provide troubleshooting and local fallback |
| R-13 | CI becomes flaky due random failures | Medium | Medium | Quality Lead | Deterministic simulation | Fixed failure count and isolated test records |
| R-14 | Development auth mistaken for production security | Medium | High | Security Owner | Explicit demo boundary and OIDC design | Block production release until real JWT validation |
| R-15 | Migration blocks or corrupts production | Low | High | Backend Lead | Expand/contract, rehearsal, backups | Halt rollout; revert app while additive schema remains |
| R-16 | Worker backlog grows silently | Medium | High | SRE | Pending count/oldest age metrics and alerts | Scale workers; pause noncritical deployments |
| R-17 | Event/metric labels create cardinality explosion | Medium | Medium | SRE | Low-cardinality metrics, IDs in logs/traces only | Drop offending labels and add recording rules |
| R-18 | Approval and author roles lack segregation | Medium | High | Governance Owner | Four-eyes policy in production | Reject self-approval for controlled models |
| R-19 | Artifact URI points to mutable bytes | Medium | High | Model Platform | Digest/signature and immutable storage | Reject deployment on digest mismatch |
| R-20 | Frontend dependency registry unavailable | Low | Medium | Platform Lead | Lock/cache dependencies in normal CI environment | Use artifact cache/mirror and committed lockfile |
