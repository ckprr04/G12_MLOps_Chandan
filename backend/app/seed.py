import csv
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.domain.enums import (
    ApprovalStatus,
    DeploymentStatus,
    FailureClass,
    LifecycleStage,
    ValidationStatus,
)
from app.models import (
    Approval,
    Deployment,
    DeploymentAttempt,
    DeploymentEvent,
    EnvironmentSlot,
    Model,
    ModelMetric,
    ModelVersion,
)


def parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def get_or_create_model(
    session: Session,
    *,
    tenant_id: str,
    slug: str,
    name: str,
    owner: str,
    framework: str,
) -> Model:
    model = session.scalar(
        select(Model).where(Model.tenant_id == tenant_id, Model.slug == slug)
    )
    if model:
        return model
    model = Model(
        tenant_id=tenant_id,
        slug=slug,
        name=name,
        owner=owner,
        description="Synthetic industrial model supplied with the technical assignment.",
        tags=["industrial", framework],
    )
    session.add(model)
    session.flush()
    return model


def get_or_create_version(
    session: Session,
    model: Model,
    *,
    version_number: str,
    framework: str,
    artifact_uri: str,
    validation_status: str = ValidationStatus.PASSED,
    approval_status: str = ApprovalStatus.APPROVED,
    lifecycle_stage: str = LifecycleStage.STAGING,
) -> ModelVersion:
    version = session.scalar(
        select(ModelVersion).where(
            ModelVersion.model_id == model.id,
            ModelVersion.version == version_number,
        )
    )
    if version:
        return version
    version = ModelVersion(
        model_id=model.id,
        version=version_number,
        framework=framework,
        algorithm="industrial-classifier",
        artifact_uri=artifact_uri,
        artifact_digest=f"sha256:demo-{model.slug}-{version_number}",
        training_data_reference=f"s3://training-data/{model.slug}/{version_number}",
        validation_status=validation_status,
        approval_status=approval_status,
        lifecycle_stage=lifecycle_stage,
    )
    session.add(version)
    session.flush()
    if approval_status == ApprovalStatus.APPROVED:
        session.add(
            Approval(
                model_version_id=version.id,
                decision=ApprovalStatus.APPROVED,
                approver_id="seed-governance-user",
                reason="Imported from assignment sample data.",
            )
        )
    return version


def seed_registry(session: Session, data_dir: Path, tenant_id: str) -> dict[tuple[str, str], ModelVersion]:
    registry = json.loads((data_dir / "sample_model_registry.json").read_text())
    versions: dict[tuple[str, str], ModelVersion] = {}
    for item in registry:
        model = get_or_create_model(
            session,
            tenant_id=tenant_id,
            slug=item["model_id"],
            name=item["name"],
            owner=item["owner"],
            framework=item["framework"],
        )
        for raw_version in item["versions"]:
            stage = raw_version["stage"]
            validation = (
                ValidationStatus.PASSED
                if stage in {"VALIDATED", "APPROVED", "STAGING", "PRODUCTION", "ARCHIVED"}
                else ValidationStatus.PENDING
            )
            approval = (
                ApprovalStatus.APPROVED if raw_version["approved"] else ApprovalStatus.PENDING
            )
            lifecycle = (
                stage
                if stage in {LifecycleStage.DRAFT, LifecycleStage.STAGING, LifecycleStage.PRODUCTION, LifecycleStage.ARCHIVED}
                else LifecycleStage.DRAFT
            )
            version = get_or_create_version(
                session,
                model,
                version_number=raw_version["version"],
                framework=item["framework"],
                artifact_uri=raw_version["artifact_uri"],
                validation_status=validation,
                approval_status=approval,
                lifecycle_stage=lifecycle,
            )
            versions[(model.slug, version.version)] = version

    # The metrics/events include models and versions absent from registry.json.
    # We create explicit synthetic records rather than silently dropping telemetry.
    supplement = {
        "compressor-anomaly-detector": {
            "name": "Compressor Anomaly Detector",
            "owner": "Condition Monitoring Team",
            "framework": "pytorch",
            "versions": ["2.0.0"],
        },
        "valve-health-model": {
            "name": "Valve Health Model",
            "owner": "Reliability AI Team",
            "framework": "scikit-learn",
            "versions": ["1.0.0", "2.0.0", "3.0.0"],
        },
    }
    for slug, definition in supplement.items():
        model = get_or_create_model(
            session,
            tenant_id=tenant_id,
            slug=slug,
            name=definition["name"],
            owner=definition["owner"],
            framework=definition["framework"],
        )
        for version_number in definition["versions"]:
            approval = (
                ApprovalStatus.PENDING
                if slug == "valve-health-model" and version_number == "3.0.0"
                else ApprovalStatus.APPROVED
            )
            version = get_or_create_version(
                session,
                model,
                version_number=version_number,
                framework=definition["framework"],
                artifact_uri=f"s3://models/{slug}/{version_number}",
                approval_status=approval,
                lifecycle_stage=(
                    LifecycleStage.DRAFT
                    if slug == "valve-health-model" and version_number == "3.0.0"
                    else LifecycleStage.STAGING
                ),
            )
            versions[(slug, version_number)] = version
    session.commit()
    return versions


def seed_metrics(session: Session, data_dir: Path, tenant_id: str) -> None:
    if session.scalar(select(ModelMetric.id).limit(1)):
        return
    with (data_dir / "sample_model_metrics.csv").open(newline="") as handle:
        for row in csv.DictReader(handle):
            timestamp = parse_datetime(row["timestamp"])
            session.add(
                ModelMetric(
                    tenant_id=tenant_id,
                    model_slug=row["model_id"],
                    version=row["version"],
                    environment=row["environment"],
                    timestamp=timestamp,
                    latency_ms=float(row["latency_ms"]),
                    throughput_rpm=float(row["throughput_rpm"]),
                    error_rate=float(row["error_rate"]),
                    quality_score=float(row["quality_score"]),
                    drift_score=float(row["drift_score"]),
                    availability=float(row["availability"]),
                    last_successful_inference_at=timestamp,
                )
            )
    session.commit()


def seed_historical_deployments(
    session: Session,
    data_dir: Path,
    tenant_id: str,
    versions: dict[tuple[str, str], ModelVersion],
) -> None:
    if session.scalar(select(Deployment.id).limit(1)):
        return
    raw_events = json.loads((data_dir / "sample_deployment_events.json").read_text())
    for raw in raw_events:
        version = versions[(raw["model_id"], raw["version"])]
        model = version.model
        is_timeout = raw["event"] == "runtime_timeout"
        is_approval = raw["event"] == "approval_validation_failed"
        deployment = Deployment(
            id=raw["deployment_id"],
            tenant_id=tenant_id,
            model_id=model.id,
            model_version_id=version.id,
            environment=raw["environment"],
            status=raw["status"],
            observed_status=raw["status"],
            requested_by="seed-operator",
            correlation_id=f"corr-{raw['deployment_id']}",
            runtime_type=version.runtime_type,
            external_operation_id=f"runtime-{raw['deployment_id']}",
            failure_class=(
                FailureClass.TRANSIENT_RUNTIME
                if is_timeout
                else FailureClass.POLICY_VIOLATION if is_approval else None
            ),
            failure_code=(
                "RUNTIME_TIMEOUT"
                if is_timeout
                else "VERSION_NOT_APPROVED" if is_approval else None
            ),
            failure_message=(
                "Seeded runtime timeout."
                if is_timeout
                else "Seeded approval validation failure." if is_approval else None
            ),
            retryable=is_timeout,
            completed_at=parse_datetime(raw["timestamp"]),
            created_at=parse_datetime(raw["timestamp"]),
            updated_at=parse_datetime(raw["timestamp"]),
        )
        session.add(deployment)
        session.flush()
        session.add(
            DeploymentAttempt(
                deployment_id=deployment.id,
                attempt_number=1,
                status=raw["status"],
                external_operation_id=deployment.external_operation_id,
                error_code=deployment.failure_code,
                error_message=deployment.failure_message,
                retryable=deployment.retryable,
                started_at=parse_datetime(raw["timestamp"]),
                completed_at=parse_datetime(raw["timestamp"]),
            )
        )
        session.add(
            DeploymentEvent(
                deployment_id=deployment.id,
                event_type=raw["event"],
                previous_status=DeploymentStatus.DEPLOYING,
                new_status=raw["status"],
                actor_type="SYSTEM",
                actor_id="seed-importer",
                correlation_id=deployment.correlation_id,
                payload={"source": "sample_deployment_events.json"},
                created_at=parse_datetime(raw["timestamp"]),
            )
        )
        if raw["status"] == DeploymentStatus.SUCCEEDED:
            slot = EnvironmentSlot(
                tenant_id=tenant_id,
                model_id=model.id,
                environment=raw["environment"],
                active_deployment_id=deployment.id,
                active_version_id=version.id,
            )
            session.add(slot)
    session.commit()


def seed_demo_data() -> None:
    settings = get_settings()
    data_dir = Path(settings.seed_data_dir).resolve()
    init_db()
    with SessionLocal() as session:
        versions = seed_registry(session, data_dir, settings.default_tenant_id)
        seed_metrics(session, data_dir, settings.default_tenant_id)
        seed_historical_deployments(session, data_dir, settings.default_tenant_id, versions)


if __name__ == "__main__":
    seed_demo_data()
