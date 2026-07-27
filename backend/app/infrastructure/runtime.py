from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class DeploymentManifest:
    tenant_id: str
    model_slug: str
    version: str
    environment: str
    artifact_uri: str
    artifact_digest: str | None
    runtime_type: str


@dataclass(frozen=True)
class RuntimeResult:
    status: str
    external_operation_id: str
    error_code: str | None = None
    error_message: str | None = None
    retryable: bool = False


class RuntimeAdapter(Protocol):
    def validate(self, manifest: DeploymentManifest) -> None: ...

    def deploy(
        self,
        manifest: DeploymentManifest,
        operation_id: str,
        *,
        failure_mode: str | None,
        should_fail: bool,
    ) -> RuntimeResult: ...

    def get_status(self, operation_id: str) -> RuntimeResult: ...


class FakeRuntimeAdapter:
    """Deterministic runtime used for demos and automated tests.

    The operation registry illustrates how a production adapter would query an
    external control plane by a stable idempotency key during reconciliation.
    """

    _operations: dict[str, RuntimeResult] = {}

    def validate(self, manifest: DeploymentManifest) -> None:
        if not manifest.artifact_uri.startswith(("s3://", "gs://", "az://", "file://")):
            raise ValueError("Unsupported artifact URI scheme")

    def deploy(
        self,
        manifest: DeploymentManifest,
        operation_id: str,
        *,
        failure_mode: str | None,
        should_fail: bool,
    ) -> RuntimeResult:
        existing = self._operations.get(operation_id)
        if existing:
            return existing
        if should_fail and failure_mode == "RUNTIME_TIMEOUT":
            result = RuntimeResult(
                status="FAILED",
                external_operation_id=operation_id,
                error_code="RUNTIME_TIMEOUT",
                error_message="The simulated model runtime timed out.",
                retryable=True,
            )
        else:
            result = RuntimeResult(status="SUCCEEDED", external_operation_id=operation_id)
        self._operations[operation_id] = result
        return result

    def get_status(self, operation_id: str) -> RuntimeResult:
        return self._operations.get(
            operation_id,
            RuntimeResult(
                status="UNKNOWN",
                external_operation_id=operation_id,
                error_code="OPERATION_NOT_FOUND",
                retryable=True,
            ),
        )
