from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import ApprovalStatus, LifecycleStage, ValidationStatus
from app.domain.errors import AppError
from app.domain.policies import assert_can_approve
from app.models import Approval, Model, ModelVersion
from app.schemas import ApprovalRequest, ModelCreate, VersionCreate
from app.security import Principal


def create_model(session: Session, principal: Principal, payload: ModelCreate) -> Model:
    model = Model(
        tenant_id=principal.tenant_id,
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
        owner=payload.owner,
        tags=payload.tags,
    )
    session.add(model)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            "MODEL_ALREADY_EXISTS",
            f"Model '{payload.slug}' already exists in this tenant.",
            status_code=409,
        ) from exc
    session.refresh(model)
    return model


def list_models(
    session: Session,
    principal: Principal,
    *,
    page: int,
    page_size: int,
    search_text: str | None,
) -> tuple[list[Model], int]:
    filters = [Model.tenant_id == principal.tenant_id]
    if search_text:
        term = f"%{search_text.lower()}%"
        filters.append(or_(func.lower(Model.name).like(term), func.lower(Model.slug).like(term)))
    total = session.scalar(select(func.count()).select_from(Model).where(*filters)) or 0
    models = list(
        session.scalars(
            select(Model)
            .where(*filters)
            .order_by(Model.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).unique()
    )
    return models, total


def get_model(session: Session, principal: Principal, model_ref: str) -> Model:
    model = session.scalar(
        select(Model).where(
            Model.tenant_id == principal.tenant_id,
            or_(Model.id == model_ref, Model.slug == model_ref),
        )
    )
    if not model:
        raise AppError("MODEL_NOT_FOUND", "Model not found.", status_code=404)
    return model


def create_version(
    session: Session,
    principal: Principal,
    model_ref: str,
    payload: VersionCreate,
) -> ModelVersion:
    model = get_model(session, principal, model_ref)
    version = ModelVersion(
        model_id=model.id,
        version=payload.version,
        framework=payload.framework,
        algorithm=payload.algorithm,
        artifact_uri=payload.artifact_uri,
        artifact_digest=payload.artifact_digest,
        training_data_reference=payload.training_data_reference,
        runtime_type=payload.runtime_type,
        input_schema_version=payload.input_schema_version,
        output_schema_version=payload.output_schema_version,
        metadata_json=payload.metadata,
    )
    session.add(version)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            "VERSION_ALREADY_EXISTS",
            f"Version '{payload.version}' already exists for model '{model.slug}'.",
            status_code=409,
        ) from exc
    session.refresh(version)
    return version


def list_versions(session: Session, principal: Principal, model_ref: str) -> list[ModelVersion]:
    model = get_model(session, principal, model_ref)
    return list(
        session.scalars(
            select(ModelVersion)
            .where(ModelVersion.model_id == model.id)
            .order_by(ModelVersion.created_at.desc())
        ).unique()
    )


def get_version(
    session: Session,
    principal: Principal,
    model_ref: str,
    version_number: str,
) -> ModelVersion:
    model = get_model(session, principal, model_ref)
    version = session.scalar(
        select(ModelVersion).where(
            ModelVersion.model_id == model.id,
            ModelVersion.version == version_number,
        )
    )
    if not version:
        raise AppError("VERSION_NOT_FOUND", "Model version not found.", status_code=404)
    return version


def record_validation(
    session: Session,
    principal: Principal,
    model_ref: str,
    version_number: str,
    *,
    passed: bool,
) -> ModelVersion:
    version = get_version(session, principal, model_ref, version_number)
    if version.lifecycle_stage == LifecycleStage.ARCHIVED:
        raise AppError("ARCHIVED_VERSION", "An archived version cannot be validated.", status_code=409)
    version.validation_status = ValidationStatus.PASSED if passed else ValidationStatus.FAILED
    if not passed:
        version.approval_status = ApprovalStatus.PENDING
    version.lock_version += 1
    session.commit()
    session.refresh(version)
    return version


def record_approval(
    session: Session,
    principal: Principal,
    model_ref: str,
    version_number: str,
    payload: ApprovalRequest,
) -> ModelVersion:
    version = get_version(session, principal, model_ref, version_number)
    if payload.decision == ApprovalStatus.APPROVED:
        assert_can_approve(version.validation_status, version.lifecycle_stage)
    approval = Approval(
        model_version_id=version.id,
        decision=payload.decision,
        approver_id=principal.user_id,
        reason=payload.reason,
        evidence_reference=payload.evidence_reference,
    )
    version.approval_status = payload.decision
    version.lock_version += 1
    session.add(approval)
    session.commit()
    session.refresh(version)
    return version
