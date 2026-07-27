from uuid import uuid4

from app.workers.deployment_worker import process_next_job, reconcile_uncertain_deployments
from tests.helpers import create_model_and_version, deploy


def test_unapproved_version_cannot_deploy_to_production(client, headers):
    create_model_and_version(
        client, headers, slug="unapproved-model", version="1.0.0", approve=False
    )
    response = deploy(
        client,
        headers,
        slug="unapproved-model",
        version="1.0.0",
        environment="production",
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "VERSION_NOT_APPROVED"


def test_idempotent_request_returns_same_deployment(client, headers):
    create_model_and_version(client, headers, slug="idem-model", version="1.0.0")
    key = f"key-{uuid4().hex}"
    payload = {"model_id": "idem-model", "version": "1.0.0", "environment": "staging"}
    first = client.post(
        "/api/v1/deployments",
        headers={**headers, "Idempotency-Key": key},
        json=payload,
    )
    second = client.post(
        "/api/v1/deployments",
        headers={**headers, "Idempotency-Key": key},
        json=payload,
    )
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["id"] == second.json()["id"]

    conflict = client.post(
        "/api/v1/deployments",
        headers={**headers, "Idempotency-Key": key},
        json={**payload, "environment": "production"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_async_deployment_completes(client, headers):
    create_model_and_version(client, headers, slug="async-model", version="1.0.0")
    requested = deploy(client, headers, slug="async-model", version="1.0.0")
    assert requested.status_code == 202
    assert requested.json()["status"] == "REQUESTED"

    assert process_next_job() is True
    completed = client.get(f"/api/v1/deployments/{requested.json()['id']}", headers=headers)
    assert completed.json()["status"] == "SUCCEEDED"
    assert [event["event_type"] for event in completed.json()["events"]] == [
        "deployment_requested",
        "deployment_validation_started",
        "runtime_deployment_started",
        "deployment_completed",
    ]


def test_runtime_timeout_is_retryable_and_second_attempt_succeeds(client, headers):
    create_model_and_version(client, headers, slug="retry-model", version="1.0.0")
    requested = deploy(
        client,
        headers,
        slug="retry-model",
        version="1.0.0",
        environment="staging",
        simulation_failure_mode="RUNTIME_TIMEOUT",
        simulation_fail_attempts=1,
    )
    process_next_job()
    failed = client.get(f"/api/v1/deployments/{requested.json()['id']}", headers=headers)
    assert failed.json()["status"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert failed.json()["allowed_actions"] == ["RETRY"]

    retried = client.post(
        f"/api/v1/deployments/{requested.json()['id']}/retry", headers=headers
    )
    assert retried.status_code == 202
    process_next_job()
    completed = client.get(f"/api/v1/deployments/{requested.json()['id']}", headers=headers)
    assert completed.json()["status"] == "SUCCEEDED"
    assert len(completed.json()["attempts"]) == 2


def test_external_success_internal_failure_is_reconciled(client, headers):
    create_model_and_version(client, headers, slug="reconcile-model", version="1.0.0")
    requested = deploy(
        client,
        headers,
        slug="reconcile-model",
        version="1.0.0",
        environment="staging",
        simulation_failure_mode="INTERNAL_DB_FAILURE",
        simulation_fail_attempts=1,
    )
    process_next_job()
    uncertain = client.get(f"/api/v1/deployments/{requested.json()['id']}", headers=headers)
    assert uncertain.json()["status"] == "DEPLOYING"

    assert reconcile_uncertain_deployments() == 1
    repaired = client.get(f"/api/v1/deployments/{requested.json()['id']}", headers=headers)
    assert repaired.json()["status"] == "SUCCEEDED"
    assert any(event["event_type"] == "deployment_reconciled" for event in repaired.json()["events"])


def test_production_rollback_creates_new_deployment(client, headers):
    create_model_and_version(client, headers, slug="rollback-model", version="1.0.0")
    first = deploy(client, headers, slug="rollback-model", version="1.0.0")
    process_next_job()
    first_details = client.get(
        f"/api/v1/deployments/{first.json()['id']}", headers=headers
    ).json()
    assert first_details["allowed_actions"] == []

    client.post(
        "/api/v1/models/rollback-model/versions",
        headers=headers,
        json={
            "version": "2.0.0",
            "framework": "scikit-learn",
            "algorithm": "gradient-boosting",
            "artifact_uri": "s3://models/rollback/2.0.0",
        },
    )
    client.post(
        "/api/v1/models/rollback-model/versions/2.0.0/validate",
        headers=headers,
        json={"passed": True, "reason": "Validation passed"},
    )
    client.post(
        "/api/v1/models/rollback-model/versions/2.0.0/approvals",
        headers=headers,
        json={"decision": "APPROVED", "reason": "Approved"},
    )
    second = deploy(client, headers, slug="rollback-model", version="2.0.0")
    process_next_job()

    second_details = client.get(
        f"/api/v1/deployments/{second.json()['id']}", headers=headers
    ).json()
    assert second_details["allowed_actions"] == ["ROLLBACK"]

    superseded_first = client.get(
        f"/api/v1/deployments/{first.json()['id']}", headers=headers
    ).json()
    assert superseded_first["allowed_actions"] == []

    rollback = client.post(
        f"/api/v1/deployments/{second.json()['id']}/rollback",
        headers={**headers, "Idempotency-Key": f"rollback-{uuid4().hex}"},
    )
    assert rollback.status_code == 202
    assert rollback.json()["operation"] == "ROLLBACK"
    assert rollback.json()["version"] == "1.0.0"
    process_next_job()

    original = client.get(f"/api/v1/deployments/{second.json()['id']}", headers=headers)
    rolled_back = client.get(f"/api/v1/deployments/{rollback.json()['id']}", headers=headers)
    assert original.json()["status"] == "ROLLED_BACK"
    assert rolled_back.json()["status"] == "SUCCEEDED"
