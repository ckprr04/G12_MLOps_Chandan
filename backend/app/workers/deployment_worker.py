import logging
import os
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.domain.enums import (
    DeploymentOperation,
    DeploymentStatus,
    Environment,
    FailureClass,
    JobStatus,
    LifecycleStage,
)
from app.infrastructure.runtime import DeploymentManifest, FakeRuntimeAdapter
from app.models import (
    Deployment,
    DeploymentAttempt,
    DeploymentJob,
    EnvironmentSlot,
    ModelVersion,
)
from app.observability import configure_logging, correlation_id_var
from app.services.deployments import append_event, transition

logger = logging.getLogger(__name__)
worker_id = f"{socket.gethostname()}-{os.getpid()}"
runtime = FakeRuntimeAdapter()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def claim_next_job(session: Session) -> DeploymentJob | None:
    job = session.scalar(
        select(DeploymentJob)
        .where(
            DeploymentJob.status == JobStatus.PENDING,
            DeploymentJob.available_at <= utcnow(),
        )
        .order_by(DeploymentJob.created_at)
        .with_for_update(skip_locked=True)
    )
    if not job:
        session.rollback()
        return None
    job.status = JobStatus.IN_PROGRESS
    job.claimed_by = worker_id
    job.claimed_at = utcnow()
    session.commit()
    session.refresh(job)
    return job


def _slot_for(session: Session, deployment: Deployment) -> EnvironmentSlot:
    slot = session.scalar(
        select(EnvironmentSlot)
        .where(
            EnvironmentSlot.tenant_id == deployment.tenant_id,
            EnvironmentSlot.model_id == deployment.model_id,
            EnvironmentSlot.environment == deployment.environment,
        )
        .with_for_update()
    )
    if slot is None:
        raise RuntimeError("Environment slot not found for deployment")
    return slot


def _fail_deployment(
    session: Session,
    deployment: Deployment,
    attempt: DeploymentAttempt,
    job: DeploymentJob,
    *,
    failure_class: str,
    code: str,
    message: str,
    retryable: bool,
) -> None:
    transition(
        session,
        deployment,
        DeploymentStatus.FAILED,
        event_type="deployment_failed",
        payload={"failure_class": failure_class, "code": code, "retryable": retryable},
    )
    deployment.failure_class = failure_class
    deployment.failure_code = code
    deployment.failure_message = message
    deployment.retryable = retryable
    deployment.observed_status = DeploymentStatus.FAILED
    deployment.completed_at = utcnow()
    attempt.status = DeploymentStatus.FAILED
    attempt.error_code = code
    attempt.error_message = message
    attempt.retryable = retryable
    attempt.completed_at = utcnow()
    slot = _slot_for(session, deployment)
    if slot.pending_deployment_id == deployment.id:
        slot.pending_deployment_id = None
    job.status = JobStatus.COMPLETED
    job.completed_at = utcnow()
    session.commit()


def _complete_deployment(
    session: Session,
    deployment: Deployment,
    attempt: DeploymentAttempt,
    job: DeploymentJob | None,
    *,
    reconciled: bool = False,
) -> None:
    transition(
        session,
        deployment,
        DeploymentStatus.SUCCEEDED,
        event_type="deployment_reconciled" if reconciled else "deployment_completed",
        payload={"external_operation_id": deployment.external_operation_id},
    )
    deployment.observed_status = DeploymentStatus.SUCCEEDED
    deployment.retryable = False
    deployment.completed_at = utcnow()
    attempt.status = DeploymentStatus.SUCCEEDED
    attempt.completed_at = utcnow()

    slot = _slot_for(session, deployment)
    previous_active_id = slot.active_deployment_id
    previous_version_id = slot.active_version_id
    slot.active_deployment_id = deployment.id
    slot.active_version_id = deployment.model_version_id
    slot.pending_deployment_id = None
    slot.lock_version += 1

    target_version = session.get(ModelVersion, deployment.model_version_id)
    if target_version:
        target_version.lifecycle_stage = (
            LifecycleStage.PRODUCTION
            if deployment.environment == Environment.PRODUCTION
            else LifecycleStage.STAGING
        )
    if previous_version_id and previous_version_id != deployment.model_version_id:
        previous_version = session.get(ModelVersion, previous_version_id)
        if previous_version and previous_version.lifecycle_stage == LifecycleStage.PRODUCTION:
            previous_version.lifecycle_stage = LifecycleStage.STAGING

    if deployment.operation == DeploymentOperation.ROLLBACK and deployment.rollback_of_deployment_id:
        original = session.get(Deployment, deployment.rollback_of_deployment_id)
        if original:
            transition(
                session,
                original,
                DeploymentStatus.ROLLED_BACK,
                event_type="deployment_rolled_back",
                payload={"replacement_deployment_id": deployment.id},
            )
            original.completed_at = utcnow()
    elif previous_active_id:
        append_event(
            session,
            deployment,
            event_type="traffic_switched",
            previous_status=DeploymentStatus.SUCCEEDED,
            new_status=DeploymentStatus.SUCCEEDED,
            actor_type="SYSTEM",
            actor_id="deployment-worker",
            payload={"previous_active_deployment_id": previous_active_id},
        )

    if job:
        job.status = JobStatus.COMPLETED
        job.completed_at = utcnow()
    else:
        uncertain_jobs = session.scalars(
            select(DeploymentJob).where(
                DeploymentJob.deployment_id == deployment.id,
                DeploymentJob.status.in_([JobStatus.IN_PROGRESS, JobStatus.FAILED]),
            )
        )
        for uncertain_job in uncertain_jobs:
            uncertain_job.status = JobStatus.COMPLETED
            uncertain_job.completed_at = utcnow()
            uncertain_job.error_message = "Reconciled after confirmed external success"
    session.commit()


def process_job(session: Session, job: DeploymentJob) -> None:
    deployment = session.get(Deployment, job.deployment_id)
    if not deployment:
        job.status = JobStatus.FAILED
        job.error_message = "Deployment record was deleted"
        session.commit()
        return
    correlation_id_var.set(deployment.correlation_id)

    attempt_number = len(deployment.attempts) + 1
    attempt = DeploymentAttempt(
        deployment_id=deployment.id,
        attempt_number=attempt_number,
        status=DeploymentStatus.VALIDATING,
    )
    session.add(attempt)
    transition(
        session,
        deployment,
        DeploymentStatus.VALIDATING,
        event_type="deployment_validation_started",
        payload={"attempt": attempt_number},
    )
    session.commit()

    manifest = DeploymentManifest(
        tenant_id=deployment.tenant_id,
        model_slug=deployment.model.slug,
        version=deployment.model_version.version,
        environment=deployment.environment,
        artifact_uri=deployment.model_version.artifact_uri,
        artifact_digest=deployment.model_version.artifact_digest,
        runtime_type=deployment.runtime_type,
    )
    try:
        runtime.validate(manifest)
    except ValueError as exc:
        _fail_deployment(
            session,
            deployment,
            attempt,
            job,
            failure_class=FailureClass.INVALID_ARTIFACT,
            code="RUNTIME_PREFLIGHT_FAILED",
            message=str(exc),
            retryable=False,
        )
        return

    transition(
        session,
        deployment,
        DeploymentStatus.DEPLOYING,
        event_type="runtime_deployment_started",
        payload={"attempt": attempt_number},
    )
    attempt.status = DeploymentStatus.DEPLOYING
    if not deployment.external_operation_id or attempt_number > 1:
        deployment.external_operation_id = f"runtime-{deployment.id}-{attempt_number}-{uuid.uuid4().hex[:8]}"
    attempt.external_operation_id = deployment.external_operation_id
    session.commit()  # Durable operation ID before the external side effect.

    should_fail = attempt_number <= deployment.simulation_fail_attempts
    result = runtime.deploy(
        manifest,
        deployment.external_operation_id,
        failure_mode=deployment.simulation_failure_mode,
        should_fail=should_fail,
    )

    if should_fail and deployment.simulation_failure_mode == "INTERNAL_DB_FAILURE":
        # Runtime has succeeded, but persistence is deliberately left in DEPLOYING.
        # The reconciler repairs it by querying the runtime with external_operation_id.
        job.status = JobStatus.FAILED
        job.error_message = "Simulated database write failure after external success"
        session.commit()
        logger.warning("Simulated internal persistence failure after runtime success")
        return

    if result.status == "FAILED":
        _fail_deployment(
            session,
            deployment,
            attempt,
            job,
            failure_class=FailureClass.TRANSIENT_RUNTIME,
            code=result.error_code or "RUNTIME_FAILURE",
            message=result.error_message or "Runtime operation failed",
            retryable=result.retryable,
        )
        return

    _complete_deployment(session, deployment, attempt, job)
    logger.info("Deployment completed", extra={"deployment_id": deployment.id})


def process_next_job() -> bool:
    with SessionLocal() as session:
        job = claim_next_job(session)
        if not job:
            return False
        process_job(session, job)
        return True


def reconcile_uncertain_deployments() -> int:
    repaired = 0
    with SessionLocal() as session:
        deployments = list(
            session.scalars(
                select(Deployment).where(
                    Deployment.status == DeploymentStatus.DEPLOYING,
                    Deployment.external_operation_id.is_not(None),
                )
            ).unique()
        )
        for deployment in deployments:
            correlation_id_var.set(deployment.correlation_id)
            result = runtime.get_status(deployment.external_operation_id or "")
            if result.status != "SUCCEEDED":
                continue
            attempts = sorted(deployment.attempts, key=lambda item: item.attempt_number)
            if not attempts:
                continue
            _complete_deployment(session, deployment, attempts[-1], None, reconciled=True)
            repaired += 1
            logger.info("Reconciled external success", extra={"deployment_id": deployment.id})
    return repaired


def recover_stale_jobs(max_age_seconds: int = 60) -> int:
    recovered = 0
    cutoff = utcnow() - timedelta(seconds=max_age_seconds)
    with SessionLocal() as session:
        jobs = list(
            session.scalars(
                select(DeploymentJob).where(
                    DeploymentJob.status == JobStatus.IN_PROGRESS,
                    DeploymentJob.claimed_at < cutoff,
                )
            )
        )
        for job in jobs:
            deployment = session.get(Deployment, job.deployment_id)
            if deployment and deployment.status in {
                DeploymentStatus.SUCCEEDED,
                DeploymentStatus.FAILED,
                DeploymentStatus.ROLLED_BACK,
            }:
                job.status = JobStatus.COMPLETED
                job.completed_at = utcnow()
            else:
                job.status = JobStatus.PENDING
                job.claimed_by = None
                job.claimed_at = None
                job.error_message = "Recovered expired worker lease"
            recovered += 1
        session.commit()
    return recovered


def run_forever() -> None:
    settings = get_settings()
    configure_logging()
    init_db()
    logger.info("Deployment worker started", extra={"worker_id": worker_id})
    reconciliation_counter = 0
    while True:
        processed = process_next_job()
        reconciliation_counter += 1
        if reconciliation_counter >= 10:
            recover_stale_jobs(max_age_seconds=settings.reconciliation_age_seconds)
            reconcile_uncertain_deployments()
            reconciliation_counter = 0
        if not processed:
            time.sleep(settings.worker_poll_seconds)


if __name__ == "__main__":
    run_forever()
