# ADR-003: PostgreSQL for Demo Metrics, Separate Telemetry Platform for Production

## Status

Accepted for assignment scope

## Context

The supplied dataset contains a small number of daily metric points. The functional requirement is to display monitoring history and derive status. Production model runtimes may generate millions or billions of inference observations, which should not compete with control-plane transactions.

## Decision

Store supplied aggregated metric points in PostgreSQL for the executable demonstration behind a monitoring service abstraction. The production architecture separates:

- Operational runtime metrics in Prometheus-compatible storage
- High-volume analytical time series in ClickHouse/Timescale or equivalent
- Raw/long-retention evidence in object storage
- Compact current summaries/configuration in PostgreSQL

## Alternatives considered

### PostgreSQL for all raw telemetry

Rejected for production due write volume, retention and analytical scan pressure on the control-plane database.

### Prometheus only

Strong for operational metrics and alerts, but less suitable for high-cardinality model/business analytics and long-retention raw evidence.

### ClickHouse/Timescale in the assignment Compose stack

Rejected as unnecessary infrastructure for ninety synthetic rows and a time-boxed vertical slice.

## Consequences

### Positive

- Simple runnable assignment
- Monitoring interface supports later replacement
- Control-plane/telemetry boundary is explicit

### Negative

- Demo query patterns do not prove production telemetry scale
- Threshold and freshness rules remain simplified

## Follow-up actions

- Define telemetry event contract
- Add stream ingestion and partition strategy
- Add hourly/daily rollups and retention policies
- Validate thresholds and status windows with plant stakeholders
