from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import MonitoringStatus
from app.models import ModelMetric
from app.security import Principal
from app.services.registry import get_model

THRESHOLDS = {
    "warning_drift": 0.20,
    "critical_drift": 0.30,
    "warning_quality": 0.88,
    "critical_quality": 0.85,
    "warning_error_rate": 0.02,
    "critical_error_rate": 0.05,
    "warning_availability": 99.5,
    "critical_availability": 99.0,
}


def utc_now() -> datetime:
    """Return an aware UTC timestamp; isolated to keep monitoring tests deterministic."""
    return datetime.now(timezone.utc)


def list_metrics(
    session: Session,
    principal: Principal,
    model_ref: str,
    environment: str,
    limit: int,
    *,
    as_of: datetime | None = None,
) -> list[ModelMetric]:
    model = get_model(session, principal, model_ref)
    effective_as_of = as_of or utc_now()
    items = list(
        session.scalars(
            select(ModelMetric)
            .where(
                ModelMetric.tenant_id == principal.tenant_id,
                ModelMetric.model_slug == model.slug,
                ModelMetric.environment == environment,
                ModelMetric.timestamp <= effective_as_of,
            )
            .order_by(ModelMetric.timestamp.desc())
            .limit(limit)
        )
    )
    items.reverse()
    return items


def latest_metric(
    session: Session,
    principal: Principal,
    model_ref: str,
    environment: str,
    *,
    as_of: datetime | None = None,
) -> ModelMetric | None:
    metrics = list_metrics(
        session,
        principal,
        model_ref,
        environment,
        1,
        as_of=as_of,
    )
    return metrics[-1] if metrics else None


def monitoring_status(metric: ModelMetric | None) -> tuple[str, list[str]]:
    if metric is None:
        return MonitoringStatus.UNKNOWN, ["No monitoring data is available."]
    critical: list[str] = []
    warning: list[str] = []
    if metric.drift_score >= THRESHOLDS["critical_drift"]:
        critical.append("Drift is above the critical threshold.")
    elif metric.drift_score >= THRESHOLDS["warning_drift"]:
        warning.append("Drift is above the warning threshold.")
    if metric.quality_score < THRESHOLDS["critical_quality"]:
        critical.append("Quality is below the critical threshold.")
    elif metric.quality_score < THRESHOLDS["warning_quality"]:
        warning.append("Quality is below the warning threshold.")
    if metric.error_rate >= THRESHOLDS["critical_error_rate"]:
        critical.append("Error rate is above the critical threshold.")
    elif metric.error_rate >= THRESHOLDS["warning_error_rate"]:
        warning.append("Error rate is above the warning threshold.")
    if metric.availability < THRESHOLDS["critical_availability"]:
        critical.append("Availability is below the critical threshold.")
    elif metric.availability < THRESHOLDS["warning_availability"]:
        warning.append("Availability is below the warning threshold.")
    if critical:
        return MonitoringStatus.CRITICAL, critical + warning
    if warning:
        return MonitoringStatus.WARNING, warning
    return MonitoringStatus.HEALTHY, []
