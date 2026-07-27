from uuid import uuid4


def create_model_and_version(client, headers, *, slug="pump-model", version="1.0.0", approve=True):
    model_response = client.post(
        "/api/v1/models",
        headers=headers,
        json={
            "slug": slug,
            "name": slug.replace("-", " ").title(),
            "owner": "Reliability Team",
            "tags": ["industrial"],
        },
    )
    assert model_response.status_code == 201, model_response.text
    version_response = client.post(
        f"/api/v1/models/{slug}/versions",
        headers=headers,
        json={
            "version": version,
            "framework": "scikit-learn",
            "algorithm": "random-forest",
            "artifact_uri": f"s3://models/{slug}/{version}",
            "artifact_digest": f"sha256:{uuid4().hex}",
            "training_data_reference": "s3://data/train-v1",
        },
    )
    assert version_response.status_code == 201, version_response.text
    validated = client.post(
        f"/api/v1/models/{slug}/versions/{version}/validate",
        headers=headers,
        json={"passed": True, "reason": "Automated checks passed"},
    )
    assert validated.status_code == 200, validated.text
    if approve:
        approved = client.post(
            f"/api/v1/models/{slug}/versions/{version}/approvals",
            headers=headers,
            json={"decision": "APPROVED", "reason": "Governance approved"},
        )
        assert approved.status_code == 200, approved.text
    return model_response.json(), version_response.json()


def deploy(client, headers, *, slug, version, environment="production", **simulation):
    payload = {"model_id": slug, "version": version, "environment": environment, **simulation}
    return client.post(
        "/api/v1/deployments",
        headers={**headers, "Idempotency-Key": f"key-{uuid4().hex}"},
        json=payload,
    )
