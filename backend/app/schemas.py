from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import Environment


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ModelCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,159}$")
    name: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    owner: str = Field(min_length=2, max_length=200)
    tags: list[str] = Field(default_factory=list, max_length=20)


class ModelSummary(ORMModel):
    id: str
    slug: str
    name: str
    owner: str
    tags: list[str]
    created_at: datetime
    updated_at: datetime
    latest_version: str | None = None
    production_version: str | None = None
    monitoring_status: str = "UNKNOWN"


class ModelDetail(ORMModel):
    id: str
    slug: str
    name: str
    description: str | None
    owner: str
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class PaginatedModels(BaseModel):
    items: list[ModelSummary]
    page: int
    page_size: int
    total: int


class VersionCreate(BaseModel):
    version: str = Field(pattern=r"^[0-9A-Za-z][0-9A-Za-z.+_-]{0,79}$")
    framework: str = Field(min_length=2, max_length=100)
    algorithm: str = Field(min_length=2, max_length=160)
    artifact_uri: str = Field(min_length=5, max_length=500)
    artifact_digest: str | None = Field(default=None, max_length=128)
    training_data_reference: str | None = Field(default=None, max_length=500)
    runtime_type: str = Field(default="fake-runtime", min_length=2, max_length=80)
    input_schema_version: str | None = Field(default=None, max_length=80)
    output_schema_version: str | None = Field(default=None, max_length=80)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ValidationRequest(BaseModel):
    passed: bool
    reason: str = Field(min_length=3, max_length=1000)


class ApprovalRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED", "REVOKED"]
    reason: str = Field(min_length=3, max_length=1000)
    evidence_reference: str | None = Field(default=None, max_length=500)


class ApprovalResponse(ORMModel):
    id: str
    decision: str
    approver_id: str
    reason: str
    evidence_reference: str | None
    created_at: datetime


class VersionResponse(ORMModel):
    id: str
    version: str
    framework: str
    algorithm: str
    artifact_uri: str
    artifact_digest: str | None
    training_data_reference: str | None
    runtime_type: str
    input_schema_version: str | None
    output_schema_version: str | None
    metadata_json: dict[str, Any]
    validation_status: str
    approval_status: str
    lifecycle_stage: str
    created_at: datetime
    updated_at: datetime
    approvals: list[ApprovalResponse] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=list)


class DeploymentCreate(BaseModel):
    model_id: str = Field(min_length=3, description="Model slug or internal model ID")
    version: str = Field(min_length=1, max_length=80)
    environment: Environment
    simulation_failure_mode: Literal["RUNTIME_TIMEOUT", "INTERNAL_DB_FAILURE"] | None = None
    simulation_fail_attempts: int = Field(default=0, ge=0, le=5)


class DeploymentAttemptResponse(ORMModel):
    id: str
    attempt_number: int
    status: str
    external_operation_id: str | None
    error_code: str | None
    error_message: str | None
    retryable: bool
    started_at: datetime
    completed_at: datetime | None


class DeploymentEventResponse(ORMModel):
    id: str
    event_type: str
    previous_status: str | None
    new_status: str | None
    actor_type: str
    actor_id: str
    correlation_id: str
    payload: dict[str, Any]
    created_at: datetime


class DeploymentResponse(ORMModel):
    id: str
    model_id: str
    environment: str
    operation: str
    status: str
    desired_status: str
    observed_status: str | None
    requested_by: str
    correlation_id: str
    external_operation_id: str | None
    rollback_of_deployment_id: str | None
    failure_class: str | None
    failure_code: str | None
    failure_message: str | None
    retryable: bool
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    model_slug: str
    version: str
    attempts: list[DeploymentAttemptResponse]
    events: list[DeploymentEventResponse]
    allowed_actions: list[str]


class PaginatedDeployments(BaseModel):
    items: list[DeploymentResponse]
    page: int
    page_size: int
    total: int


class MetricPoint(ORMModel):
    timestamp: datetime
    version: str
    environment: str
    latency_ms: float
    throughput_rpm: float
    error_rate: float
    quality_score: float
    drift_score: float
    availability: float
    last_successful_inference_at: datetime | None


class MonitoringSummary(BaseModel):
    model_id: str
    environment: str
    status: str
    latest: MetricPoint | None
    reasons: list[str]
    thresholds: dict[str, float]


class VersionComparison(BaseModel):
    model_id: str
    left: VersionResponse
    right: VersionResponse
    changes: dict[str, dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    service: str
    database: str
