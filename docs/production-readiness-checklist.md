# Production Readiness Checklist

## Product and governance

- [ ] Model and environment ownership is defined
- [ ] Approval authority and segregation-of-duties policy is approved
- [ ] Emergency change and rollback process is documented
- [ ] Monitoring thresholds are validated by domain owners
- [ ] Audit retention and evidence requirements are agreed

## Security

- [ ] Enterprise OIDC is integrated; demo headers are disabled
- [ ] JWT validation covers signature, issuer, audience and expiry
- [ ] Tenant RLS tests pass
- [ ] Workload identity replaces static runtime credentials
- [ ] Secrets come from managed secret store
- [ ] Dependency/container scans meet policy
- [ ] Threat model covers promotion, artifact substitution and cross-tenant access

## Data and artifacts

- [ ] Artifact storage is immutable/versioned
- [ ] Digest/signature is mandatory and verified
- [ ] Training-data reference and schema contract are available
- [ ] Backup, restore and retention are tested
- [ ] Data residency requirements are satisfied

## Reliability

- [ ] PostgreSQL is managed/highly available
- [ ] Worker jobs are safe under restart and duplicate delivery
- [ ] Reconciliation alert is configured
- [ ] Dead-letter handling and manual recovery exist
- [ ] Deployment timeout/cancellation policy exists
- [ ] Rollback target compatibility checks are implemented
- [ ] Disaster-recovery RTO/RPO is agreed and rehearsed

## Performance and scale

- [ ] Capacity test covers model inventory, deployment burst and event history
- [ ] DB pool and worker concurrency are tuned
- [ ] Index/query plan review is complete
- [ ] Telemetry path is separated from transactional DB at expected volume
- [ ] HPA signals are meaningful

## Observability

- [ ] Structured logs reach central store
- [ ] Trace context propagates API → job → runtime
- [ ] API/worker/runtime dashboards exist
- [ ] Alerts cover error rate, job age, stuck deployments and reconciliation
- [ ] Runbooks link from alerts
- [ ] Sensitive fields are redacted

## Deployment and migration

- [ ] Images are signed and pinned
- [ ] SBOM is generated
- [ ] Migration is backward compatible and rehearsed
- [ ] Rollout uses canary/rolling strategy
- [ ] PDB/readiness prevent unavailable rollout
- [ ] Rollback application and database steps are tested

## Operations

- [ ] On-call owner and escalation are defined
- [ ] Change window and maintenance communication are defined
- [ ] Support dashboards and audit search are accessible
- [ ] Known limitations have accepted owners/dates
- [ ] Post-release validation and rollback criteria are explicit
