from dataclasses import dataclass

from app.domain.enums import (
    ApprovalStatus,
    DeploymentStatus,
    Environment,
    FailureClass,
    LifecycleStage,
    ValidationStatus,
)
from app.domain.errors import AppError


@dataclass(frozen=True)
class VersionPolicyView:
    model_id: str
    version: str
    validation_status: str
    approval_status: str
    lifecycle_stage: str
    artifact_uri: str
    artifact_digest: str | None


TERMINAL_DEPLOYMENT_STATES = {
    DeploymentStatus.SUCCEEDED,
    DeploymentStatus.FAILED,
    DeploymentStatus.ROLLED_BACK,
}

RETRYABLE_FAILURES = {
    FailureClass.TRANSIENT_RUNTIME,
    FailureClass.INTERNAL,
}


def assert_version_deployable(version: VersionPolicyView, environment: Environment) -> None:
    if version.lifecycle_stage == LifecycleStage.ARCHIVED:
        raise AppError(
            "VERSION_ARCHIVED",
            f"Version {version.version} is archived and cannot be deployed.",
            status_code=409,
        )
    if version.validation_status != ValidationStatus.PASSED:
        raise AppError(
            "VERSION_NOT_VALIDATED",
            f"Version {version.version} has not passed validation.",
            status_code=409,
        )
    if environment == Environment.PRODUCTION and version.approval_status != ApprovalStatus.APPROVED:
        raise AppError(
            "VERSION_NOT_APPROVED",
            f"Version {version.version} is not approved for Production deployment.",
            status_code=409,
            details={"approval_status": version.approval_status},
        )
    if not version.artifact_uri:
        raise AppError(
            "ARTIFACT_URI_REQUIRED",
            "A version cannot be deployed without an artifact URI.",
            status_code=409,
        )


def assert_can_approve(validation_status: str, lifecycle_stage: str) -> None:
    if validation_status != ValidationStatus.PASSED:
        raise AppError(
            "VALIDATION_REQUIRED",
            "Validation must pass before approval.",
            status_code=409,
        )
    if lifecycle_stage == LifecycleStage.ARCHIVED:
        raise AppError(
            "ARCHIVED_VERSION",
            "An archived version cannot be approved.",
            status_code=409,
        )


def is_retryable(failure_class: str | None) -> bool:
    return bool(failure_class and failure_class in RETRYABLE_FAILURES)
