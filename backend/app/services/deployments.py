import hashlib
import json
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import (
    ApprovalStatus,
    DeploymentOperation,
    DeploymentStatus,
    Environment,
    LifecycleStage,
    ValidationStatus,
)
from app.domain.errors import AppError
from app.domain.policies import VersionPolicyView, assert_version_deployable, is_retryable
from app.models import (
    Deployment,
    DeploymentEvent,
    DeploymentJob,
    EnvironmentSlot,
    IdempotencyRecord,
    Model,
    ModelVersion,
)
from app.schemas import DeploymentCreate
from app.security import Principal
from app.services.registry import get_model



def canonical_hash(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def append_event(
    session: Session,
    deployment: Deployment,
    *,
    event_type: str,
    previous_status: str | None,
    new_status: str | None,
    actor_type: str,
    actor_id: str,
    payload: dict | None = None,
) -> None:
    session.add(
        DeploymentEvent(
            deployment_id=deployment.id,
            event_type=event_type,
            previous_status=previous_status,
            new_status=new_status,
            actor_type=actor_type,
            actor_id=actor_id,
            correlation_id=deployment.correlation_id,
            payload=payload or {},
        )
    )


def transition(
    session: Session,
    deployment: Deployment,
    new_status: str,
    *,
    event_type: str,
    actor_type: str = "SYSTEM",
    actor_id: str = "deployment-worker",
    payload: dict | None = None,
) -> None:
    previous = deployment.status
    deployment.status = new_status
    append_event(
        session,
        deployment,
        event_type=event_type,
        previous_status=previous,
        new_status=new_status,
        actor_type=actor_type,
        actor_id=actor_id,
        payload=payload,
    )


def _version_for_deployment(
    session: Session, principal: Principal, model_ref: str, version_number: str
) -> tuple[Model, ModelVersion]:
    model = get_model(session, principal, model_ref)
    version = session.scalar(
        select(ModelVersion).where(
            ModelVersion.model_id == model.id,
            ModelVersion.version == version_number,
        )
    )
    if not version:
        raise AppError("VERSION_NOT_FOUND", "Model version not found.", status_code=404)
    return model, version


def _policy_view(model: Model, version: ModelVersion) -> VersionPolicyView:
    return VersionPolicyView(
        model_id=model.slug,
        version=version.version,
        validation_status=version.validation_status,
        approval_status=version.approval_status,
        lifecycle_stage=version.lifecycle_stage,
        artifact_uri=version.artifact_uri,
        artifact_digest=version.artifact_digest,
    )


def _get_or_create_slot(
    session: Session,
    *,
    tenant_id: str,
    model_id: str,
    environment: str,
) -> EnvironmentSlot:
    slot = session.scalar(
        select(EnvironmentSlot)
        .where(
            EnvironmentSlot.tenant_id == tenant_id,
            EnvironmentSlot.model_id == model_id,
            EnvironmentSlot.environment == environment,
        )
        .with_for_update()
    )
    if slot is None:
        slot = EnvironmentSlot(
            tenant_id=tenant_id,
            model_id=model_id,
            environment=environment,
        )
        session.add(slot)
        session.flush()
    return slot


def create_deployment(
    session: Session,
    principal: Principal,
    payload: DeploymentCreate,
    *,
    idempotency_key: str,
    correlation_id: str,
) -> Deployment:
    request_data = payload.model_dump(mode="json")
    request_hash = canonical_hash(request_data)
    existing_idempotency = session.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.tenant_id == principal.tenant_id,
            IdempotencyRecord.operation == "CREATE_DEPLOYMENT",
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
    )
    if existing_idempotency:
        if existing_idempotency.request_hash != request_hash:
            raise AppError(
                "IDEMPOTENCY_KEY_REUSED",
                "The idempotency key was previously used with a different request.",
                status_code=409,
            )
        return get_deployment(session, principal, existing_idempotency.resource_id)

    model, version = _version_for_deployment(session, principal, payload.model_id, payload.version)
    assert_version_deployable(_policy_view(model, version), payload.environment)

    slot = _get_or_create_slot(
        session,
        tenant_id=principal.tenant_id,
        model_id=model.id,
        environment=payload.environment,
    )
    if slot.pending_deployment_id:
        raise AppError(
            "PROMOTION_IN_PROGRESS",
            "Another deployment is already in progress for this model and environment.",
            status_code=409,
            details={"pending_deployment_id": slot.pending_deployment_id},
        )

    deployment = Deployment(
        tenant_id=principal.tenant_id,
        model_id=model.id,
        model_version_id=version.id,
        environment=payload.environment,
        requested_by=principal.user_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        runtime_type=version.runtime_type,
        simulation_failure_mode=payload.simulation_failure_mode,
        simulation_fail_attempts=payload.simulation_fail_attempts,
    )
    session.add(deployment)
    session.flush()
    slot.pending_deployment_id = deployment.id
    slot.lock_version += 1
    append_event(
        session,
        deployment,
        event_type="deployment_requested",
        previous_status=None,
        new_status=DeploymentStatus.REQUESTED,
        actor_type="USER",
        actor_id=principal.user_id,
        payload={"environment": payload.environment, "version": version.version},
    )
    session.add(DeploymentJob(deployment_id=deployment.id))
    session.add(
        IdempotencyRecord(
            tenant_id=principal.tenant_id,
            operation="CREATE_DEPLOYMENT",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            resource_id=deployment.id,
        )
    )
    session.commit()
    return get_deployment(session, principal, deployment.id)


def get_deployment(session: Session, principal: Principal, deployment_id: str) -> Deployment:
    deployment = session.scalar(
        select(Deployment).where(
            Deployment.id == deployment_id,
            Deployment.tenant_id == principal.tenant_id,
        )
    )
    if not deployment:
        raise AppError("DEPLOYMENT_NOT_FOUND", "Deployment not found.", status_code=404)
    deployment.events.sort(key=lambda item: item.created_at)
    deployment.attempts.sort(key=lambda item: item.attempt_number)
    return deployment


def list_deployments(
    session: Session,
    principal: Principal,
    *,
    page: int,
    page_size: int,
    status: str | None,
    environment: str | None,
) -> tuple[list[Deployment], int]:
    filters = [Deployment.tenant_id == principal.tenant_id]
    if status:
        filters.append(Deployment.status == status)
    if environment:
        filters.append(Deployment.environment == environment)
    total = session.scalar(select(func.count()).select_from(Deployment).where(*filters)) or 0
    items = list(
        session.scalars(
            select(Deployment)
            .where(*filters)
            .order_by(Deployment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).unique()
    )
    for deployment in items:
        deployment.events.sort(key=lambda event: event.created_at)
        deployment.attempts.sort(key=lambda attempt: attempt.attempt_number)
    return items, total


def retry_deployment(
    session: Session,
    principal: Principal,
    deployment_id: str,
) -> Deployment:
    deployment = get_deployment(session, principal, deployment_id)
    if deployment.status != DeploymentStatus.FAILED:
        raise AppError(
            "DEPLOYMENT_NOT_FAILED",
            "Only a failed deployment can be retried.",
            status_code=409,
        )
    if not deployment.retryable or not is_retryable(deployment.failure_class):
        raise AppError(
            "FAILURE_NOT_RETRYABLE",
            "This deployment failed for a non-retryable reason.",
            status_code=409,
            details={"failure_class": deployment.failure_class},
        )
    slot = _get_or_create_slot(
        session,
        tenant_id=principal.tenant_id,
        model_id=deployment.model_id,
        environment=deployment.environment,
    )
    if slot.pending_deployment_id and slot.pending_deployment_id != deployment.id:
        raise AppError("PROMOTION_IN_PROGRESS", "A conflicting deployment is in progress.", status_code=409)
    slot.pending_deployment_id = deployment.id
    transition(
        session,
        deployment,
        DeploymentStatus.REQUESTED,
        event_type="deployment_retry_requested",
        actor_type="USER",
        actor_id=principal.user_id,
    )
    deployment.failure_class = None
    deployment.failure_code = None
    deployment.failure_message = None
    deployment.retryable = False
    deployment.completed_at = None
    session.add(DeploymentJob(deployment_id=deployment.id))
    session.commit()
    return get_deployment(session, principal, deployment.id)


def request_rollback(
    session: Session,
    principal: Principal,
    deployment_id: str,
    *,
    idempotency_key: str,
    correlation_id: str,
) -> Deployment:
    current = get_deployment(session, principal, deployment_id)
    if current.environment != Environment.PRODUCTION:
        raise AppError(
            "ROLLBACK_REQUIRES_PRODUCTION",
            "Rollback is supported only for Production deployments in this scope.",
            status_code=409,
        )
    if current.status != DeploymentStatus.SUCCEEDED:
        raise AppError(
            "ROLLBACK_SOURCE_NOT_ACTIVE",
            "Only a successful deployment can be rolled back.",
            status_code=409,
        )
    previous = session.scalar(
        select(Deployment)
        .where(
            Deployment.tenant_id == principal.tenant_id,
            Deployment.model_id == current.model_id,
            Deployment.environment == current.environment,
            Deployment.status == DeploymentStatus.SUCCEEDED,
            Deployment.id != current.id,
            Deployment.model_version_id != current.model_version_id,
            Deployment.created_at < current.created_at,
        )
        .order_by(Deployment.created_at.desc())
    )
    if not previous:
        raise AppError(
            "NO_KNOWN_GOOD_VERSION",
            "No previous successful Production deployment is available for rollback.",
            status_code=409,
        )
    target_version = previous.model_version
    assert_version_deployable(_policy_view(previous.model, target_version), Environment.PRODUCTION)

    rollback_payload = {
        "source_deployment_id": current.id,
        "target_deployment_id": previous.id,
        "target_version": target_version.version,
    }
    request_hash = canonical_hash(rollback_payload)
    existing = session.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.tenant_id == principal.tenant_id,
            IdempotencyRecord.operation == "ROLLBACK_DEPLOYMENT",
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
    )
    if existing:
        if existing.request_hash != request_hash:
            raise AppError("IDEMPOTENCY_KEY_REUSED", "Rollback key reused.", status_code=409)
        return get_deployment(session, principal, existing.resource_id)

    slot = _get_or_create_slot(
        session,
        tenant_id=principal.tenant_id,
        model_id=current.model_id,
        environment=current.environment,
    )
    if slot.active_deployment_id != current.id:
        raise AppError(
            "DEPLOYMENT_NOT_CURRENTLY_ACTIVE",
            "The selected deployment is no longer the active Production deployment.",
            status_code=409,
        )
    if slot.pending_deployment_id:
        raise AppError("PROMOTION_IN_PROGRESS", "A deployment is already in progress.", status_code=409)

    rollback = Deployment(
        tenant_id=principal.tenant_id,
        model_id=current.model_id,
        model_version_id=target_version.id,
        environment=current.environment,
        operation=DeploymentOperation.ROLLBACK,
        requested_by=principal.user_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        runtime_type=target_version.runtime_type,
        rollback_of_deployment_id=current.id,
    )
    session.add(rollback)
    session.flush()
    slot.pending_deployment_id = rollback.id
    append_event(
        session,
        rollback,
        event_type="rollback_requested",
        previous_status=None,
        new_status=DeploymentStatus.REQUESTED,
        actor_type="USER",
        actor_id=principal.user_id,
        payload=rollback_payload,
    )
    session.add(DeploymentJob(deployment_id=rollback.id))
    session.add(
        IdempotencyRecord(
            tenant_id=principal.tenant_id,
            operation="ROLLBACK_DEPLOYMENT",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            resource_id=rollback.id,
        )
    )
    session.commit()
    return get_deployment(session, principal, rollback.id)


def allowed_actions(session: Session, deployment: Deployment) -> list[str]:
    actions: list[str] = []
    if (
        deployment.status == DeploymentStatus.FAILED
        and deployment.retryable
        and is_retryable(deployment.failure_class)
    ):
        actions.append("RETRY")
    if deployment.status == DeploymentStatus.SUCCEEDED and deployment.environment == Environment.PRODUCTION:
        slot = session.scalar(
            select(EnvironmentSlot).where(
                EnvironmentSlot.tenant_id == deployment.tenant_id,
                EnvironmentSlot.model_id == deployment.model_id,
                EnvironmentSlot.environment == deployment.environment,
            )
        )
        if slot is None or slot.active_deployment_id != deployment.id:
            return actions
        previous_id = session.scalar(
            select(Deployment.id)
            .where(
                Deployment.tenant_id == deployment.tenant_id,
                Deployment.model_id == deployment.model_id,
                Deployment.environment == deployment.environment,
                Deployment.status == DeploymentStatus.SUCCEEDED,
                Deployment.id != deployment.id,
                Deployment.model_version_id != deployment.model_version_id,
                Deployment.created_at < deployment.created_at,
            )
            .order_by(Deployment.created_at.desc())
        )
        if previous_id:
            actions.append("ROLLBACK")
    return actions


def allowed_version_actions(version: ModelVersion) -> list[str]:
    if version.lifecycle_stage == LifecycleStage.ARCHIVED:
        return []

    actions: list[str] = []
    if version.validation_status == ValidationStatus.PENDING:
        actions.append("VALIDATE")
    if (
        version.validation_status == ValidationStatus.PASSED
        and version.approval_status != ApprovalStatus.APPROVED
    ):
        actions.append("APPROVE")
    if version.validation_status == ValidationStatus.PASSED:
        actions.append("DEPLOY_STAGING")
    if (
        version.validation_status == ValidationStatus.PASSED
        and version.approval_status == ApprovalStatus.APPROVED
    ):
        actions.append("DEPLOY_PRODUCTION")
    return actions
