from types import SimpleNamespace

from app.domain.enums import ApprovalStatus, LifecycleStage, ValidationStatus
from app.services.deployments import allowed_version_actions
from tests.helpers import create_model_and_version


def test_version_requires_validation_before_approval(client, headers):
    client.post(
        "/api/v1/models",
        headers=headers,
        json={"slug": "motor-model", "name": "Motor Model", "owner": "AI Team"},
    )
    client.post(
        "/api/v1/models/motor-model/versions",
        headers=headers,
        json={
            "version": "1.0.0",
            "framework": "pytorch",
            "algorithm": "autoencoder",
            "artifact_uri": "s3://models/motor/1.0.0",
        },
    )
    response = client.post(
        "/api/v1/models/motor-model/versions/1.0.0/approvals",
        headers=headers,
        json={"decision": "APPROVED", "reason": "Looks good"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "VALIDATION_REQUIRED"


def test_register_list_and_compare_versions(client, headers):
    create_model_and_version(client, headers, slug="bearing-model", version="1.0.0")
    client.post(
        "/api/v1/models/bearing-model/versions",
        headers=headers,
        json={
            "version": "2.0.0",
            "framework": "pytorch",
            "algorithm": "transformer",
            "artifact_uri": "s3://models/bearing/2.0.0",
        },
    )
    listed = client.get("/api/v1/models?search=bearing", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    compared = client.get(
        "/api/v1/models/bearing-model/versions/compare/result?left=1.0.0&right=2.0.0",
        headers=headers,
    )
    assert compared.status_code == 200
    assert "framework" in compared.json()["changes"]


def test_archived_version_has_no_operational_actions():
    archived = SimpleNamespace(
        lifecycle_stage=LifecycleStage.ARCHIVED,
        validation_status=ValidationStatus.PASSED,
        approval_status=ApprovalStatus.APPROVED,
    )

    assert allowed_version_actions(archived) == []


def test_production_action_requires_validation_and_approval():
    pending_validation = SimpleNamespace(
        lifecycle_stage=LifecycleStage.DRAFT,
        validation_status=ValidationStatus.PENDING,
        approval_status=ApprovalStatus.APPROVED,
    )

    assert allowed_version_actions(pending_validation) == ["VALIDATE"]
