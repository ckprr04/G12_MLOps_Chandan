from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.enums import Environment, LifecycleStage
from app.models import ModelVersion
from app.observability import DEPLOYMENT_COMMANDS_TOTAL, correlation_id_var
from app.schemas import (
    ApprovalRequest,
    DeploymentCreate,
    DeploymentEventResponse,
    DeploymentResponse,
    HealthResponse,
    MetricPoint,
    ModelCreate,
    ModelDetail,
    ModelSummary,
    MonitoringSummary,
    PaginatedDeployments,
    PaginatedModels,
    ValidationRequest,
    VersionComparison,
    VersionCreate,
    VersionResponse,
)
from app.security import Principal, get_principal, require_roles
from app.services import deployments as deployment_service
from app.services import monitoring as monitoring_service
from app.services import registry as registry_service

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


def version_response(version: ModelVersion) -> VersionResponse:
    result = VersionResponse.model_validate(version)
    result.allowed_actions = deployment_service.allowed_version_actions(version)
    return result


def deployment_response(session: Session, deployment) -> DeploymentResponse:
    return DeploymentResponse(
        id=deployment.id,
        model_id=deployment.model_id,
        environment=deployment.environment,
        operation=deployment.operation,
        status=deployment.status,
        desired_status=deployment.desired_status,
        observed_status=deployment.observed_status,
        requested_by=deployment.requested_by,
        correlation_id=deployment.correlation_id,
        external_operation_id=deployment.external_operation_id,
        rollback_of_deployment_id=deployment.rollback_of_deployment_id,
        failure_class=deployment.failure_class,
        failure_code=deployment.failure_code,
        failure_message=deployment.failure_message,
        retryable=deployment.retryable,
        created_at=deployment.created_at,
        updated_at=deployment.updated_at,
        completed_at=deployment.completed_at,
        model_slug=deployment.model.slug,
        version=deployment.model_version.version,
        attempts=deployment.attempts,
        events=deployment.events,
        allowed_actions=deployment_service.allowed_actions(session, deployment),
    )


@router.post("/models", response_model=ModelDetail, status_code=status.HTTP_201_CREATED)
def create_model(
    payload: ModelCreate,
    session: DbSession,
    principal: Principal = Depends(require_roles("model_author")),
):
    return registry_service.create_model(session, principal, payload)


@router.get("/models", response_model=PaginatedModels)
def list_models(
    session: DbSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    principal: Principal = Depends(get_principal),
):
    models, total = registry_service.list_models(
        session, principal, page=page, page_size=page_size, search_text=search
    )
    items: list[ModelSummary] = []
    for model in models:
        ordered = sorted(model.versions, key=lambda item: item.created_at, reverse=True)
        latest = ordered[0].version if ordered else None
        production = next(
            (item.version for item in ordered if item.lifecycle_stage == LifecycleStage.PRODUCTION),
            None,
        )
        latest_metric = monitoring_service.latest_metric(
            session,
            principal,
            model.slug,
            Environment.PRODUCTION,
        )
        monitor_status, _ = monitoring_service.monitoring_status(latest_metric)
        items.append(
            ModelSummary(
                id=model.id,
                slug=model.slug,
                name=model.name,
                owner=model.owner,
                tags=model.tags,
                created_at=model.created_at,
                updated_at=model.updated_at,
                latest_version=latest,
                production_version=production,
                monitoring_status=monitor_status,
            )
        )
    return PaginatedModels(items=items, page=page, page_size=page_size, total=total)


@router.get("/models/{model_id}", response_model=ModelDetail)
def get_model(
    model_id: str,
    session: DbSession,
    principal: Principal = Depends(get_principal),
):
    return registry_service.get_model(session, principal, model_id)


@router.post(
    "/models/{model_id}/versions",
    response_model=VersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_version(
    model_id: str,
    payload: VersionCreate,
    session: DbSession,
    principal: Principal = Depends(require_roles("model_author")),
):
    return version_response(
        registry_service.create_version(session, principal, model_id, payload)
    )


@router.get("/models/{model_id}/versions", response_model=list[VersionResponse])
def list_versions(
    model_id: str,
    session: DbSession,
    principal: Principal = Depends(get_principal),
):
    return [
        version_response(item)
        for item in registry_service.list_versions(session, principal, model_id)
    ]


@router.get("/models/{model_id}/versions/{version}", response_model=VersionResponse)
def get_version(
    model_id: str,
    version: str,
    session: DbSession,
    principal: Principal = Depends(get_principal),
):
    return version_response(
        registry_service.get_version(session, principal, model_id, version)
    )


@router.post("/models/{model_id}/versions/{version}/validate", response_model=VersionResponse)
def validate_version(
    model_id: str,
    version: str,
    payload: ValidationRequest,
    session: DbSession,
    principal: Principal = Depends(require_roles("validator")),
):
    return version_response(
        registry_service.record_validation(
            session, principal, model_id, version, passed=payload.passed
        )
    )


@router.post("/models/{model_id}/versions/{version}/approvals", response_model=VersionResponse)
def approve_version(
    model_id: str,
    version: str,
    payload: ApprovalRequest,
    session: DbSession,
    principal: Principal = Depends(require_roles("approver")),
):
    return version_response(
        registry_service.record_approval(session, principal, model_id, version, payload)
    )


@router.get("/models/{model_id}/versions/compare/result", response_model=VersionComparison)
def compare_versions(
    model_id: str,
    session: DbSession,
    left: str = Query(min_length=1),
    right: str = Query(min_length=1),
    principal: Principal = Depends(get_principal),
):
    left_version = registry_service.get_version(session, principal, model_id, left)
    right_version = registry_service.get_version(session, principal, model_id, right)
    fields = [
        "framework",
        "algorithm",
        "artifact_uri",
        "artifact_digest",
        "training_data_reference",
        "runtime_type",
        "input_schema_version",
        "output_schema_version",
        "validation_status",
        "approval_status",
        "lifecycle_stage",
    ]
    changes = {
        field: {"left": getattr(left_version, field), "right": getattr(right_version, field)}
        for field in fields
        if getattr(left_version, field) != getattr(right_version, field)
    }
    return VersionComparison(
        model_id=model_id,
        left=version_response(left_version),
        right=version_response(right_version),
        changes=changes,
    )


@router.post("/deployments", response_model=DeploymentResponse, status_code=status.HTTP_202_ACCEPTED)
def create_deployment(
    payload: DeploymentCreate,
    session: DbSession,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=160)],
    principal: Principal = Depends(require_roles("deployer", "production_operator")),
):
    if payload.environment == Environment.PRODUCTION and not (
        {"production_operator", "admin"} & principal.roles
    ):
        from app.domain.errors import AppError

        raise AppError(
            "PRODUCTION_ROLE_REQUIRED",
            "Production deployment requires the production_operator role.",
            status_code=403,
        )
    deployment = deployment_service.create_deployment(
        session,
        principal,
        payload,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id_var.get(),
    )
    DEPLOYMENT_COMMANDS_TOTAL.labels(operation="DEPLOY", environment=payload.environment).inc()
    return deployment_response(session, deployment)


@router.get("/deployments", response_model=PaginatedDeployments)
def list_deployments(
    session: DbSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    status_filter: str | None = Query(default=None, alias="status"),
    environment: str | None = Query(default=None),
    principal: Principal = Depends(get_principal),
):
    items, total = deployment_service.list_deployments(
        session,
        principal,
        page=page,
        page_size=page_size,
        status=status_filter,
        environment=environment,
    )
    return PaginatedDeployments(
        items=[deployment_response(session, item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/deployments/{deployment_id}", response_model=DeploymentResponse)
def get_deployment(
    deployment_id: str,
    session: DbSession,
    principal: Principal = Depends(get_principal),
):
    return deployment_response(
        session, deployment_service.get_deployment(session, principal, deployment_id)
    )


@router.get(
    "/deployments/{deployment_id}/events",
    response_model=list[DeploymentEventResponse],
)
def get_deployment_events(
    deployment_id: str,
    session: DbSession,
    principal: Principal = Depends(get_principal),
):
    return deployment_service.get_deployment(session, principal, deployment_id).events


@router.post(
    "/deployments/{deployment_id}/retry",
    response_model=DeploymentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_deployment(
    deployment_id: str,
    session: DbSession,
    principal: Principal = Depends(require_roles("deployer", "production_operator")),
):
    return deployment_response(
        session, deployment_service.retry_deployment(session, principal, deployment_id)
    )


@router.post(
    "/deployments/{deployment_id}/rollback",
    response_model=DeploymentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def rollback_deployment(
    deployment_id: str,
    session: DbSession,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=160)],
    principal: Principal = Depends(require_roles("production_operator")),
):
    deployment = deployment_service.request_rollback(
        session,
        principal,
        deployment_id,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id_var.get(),
    )
    DEPLOYMENT_COMMANDS_TOTAL.labels(
        operation="ROLLBACK", environment=deployment.environment
    ).inc()
    return deployment_response(session, deployment)


@router.get("/models/{model_id}/metrics", response_model=list[MetricPoint])
def get_metrics(
    model_id: str,
    session: DbSession,
    environment: str = Query(default="production"),
    limit: int = Query(default=30, ge=1, le=365),
    principal: Principal = Depends(get_principal),
):
    return monitoring_service.list_metrics(
        session, principal, model_id, environment, limit
    )


@router.get("/models/{model_id}/monitoring-summary", response_model=MonitoringSummary)
def get_monitoring_summary(
    model_id: str,
    session: DbSession,
    environment: str = Query(default="production"),
    principal: Principal = Depends(get_principal),
):
    latest = monitoring_service.latest_metric(
        session,
        principal,
        model_id,
        environment,
    )
    monitor_status, reasons = monitoring_service.monitoring_status(latest)
    return MonitoringSummary(
        model_id=model_id,
        environment=environment,
        status=monitor_status,
        latest=MetricPoint.model_validate(latest) if latest else None,
        reasons=reasons,
        thresholds=monitoring_service.THRESHOLDS,
    )


@router.get("/health", response_model=HealthResponse)
def health(session: DbSession):
    session.execute(text("SELECT 1"))
    return HealthResponse(status="healthy", service="api", database="reachable")


@router.get("/health/live")
def live():
    return {"status": "alive"}


@router.get("/health/ready")
def ready(session: DbSession):
    session.execute(text("SELECT 1"))
    return {"status": "ready", "database": "reachable"}
