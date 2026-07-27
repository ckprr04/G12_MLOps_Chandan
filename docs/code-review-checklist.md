# Code Review Checklist

## Product and domain

- [ ] Change maps to a documented user outcome or acceptance criterion
- [ ] Domain invariant is backend-enforced
- [ ] Validation, approval and lifecycle semantics remain distinct
- [ ] Failure class and allowed remediation are explicit
- [ ] Audit history is appended rather than overwritten

## API

- [ ] Request and response are typed
- [ ] Correct status code is used
- [ ] Error follows shared envelope and includes correlation ID
- [ ] Collection query is bounded/paginated
- [ ] Tenant comes from principal context
- [ ] Command requiring idempotency validates the key and payload hash
- [ ] OpenAPI schema remains backward compatible

## Persistence and concurrency

- [ ] Transaction boundary is clear
- [ ] External side effect is not hidden inside an unsafe DB transaction assumption
- [ ] Required unique constraints and indexes exist
- [ ] Race condition behavior is tested or explicitly reasoned
- [ ] Migration follows expand/contract and has downgrade/rollback consideration

## Worker and runtime

- [ ] Job ownership is durable
- [ ] Processing is safe under at-least-once delivery
- [ ] External operation has a stable ID
- [ ] Retry preserves previous attempt evidence
- [ ] Reconciliation path exists for uncertain outcome
- [ ] Runtime-specific behavior is behind adapter boundary

## Security

- [ ] Authorization is enforced server-side
- [ ] Production privilege is not implied by a UI control
- [ ] No secret or sensitive payload is logged
- [ ] Tenant IDs scope database/storage/cache/job keys
- [ ] New dependency or endpoint has threat considerations

## Angular

- [ ] Component handles loading, empty, success and error states
- [ ] Subscription lifecycle is bounded
- [ ] Polling stops at terminal state
- [ ] Component consumes DTOs rather than backend persistence shape
- [ ] Action visibility uses backend `allowed_actions`
- [ ] Accessible label/navigation/table semantics are present
- [ ] Responsive behavior is acceptable

## Tests and operations

- [ ] Success path and meaningful failure path are tested
- [ ] Test is deterministic
- [ ] Logging/metrics impact is considered
- [ ] Health/readiness behavior remains correct
- [ ] README/runbook is updated when operator workflow changes
