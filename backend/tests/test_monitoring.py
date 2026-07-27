from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models import ModelMetric
from app.services import monitoring


def _metric(*, timestamp: datetime, quality: float = 0.90) -> ModelMetric:
    return ModelMetric(
        tenant_id="tenant-test",
        model_slug="telemetry-model",
        version="1.0.0",
        environment="production",
        timestamp=timestamp,
        latency_ms=90.0,
        throughput_rpm=1000.0,
        error_rate=0.01,
        quality_score=quality,
        drift_score=0.10,
        availability=99.9,
        last_successful_inference_at=timestamp,
    )


def test_future_metrics_are_excluded(client, headers, monkeypatch):
    fixed_now = datetime(2026, 7, 26, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(monitoring, "utc_now", lambda: fixed_now)

    created = client.post(
        "/api/v1/models",
        headers=headers,
        json={"slug": "telemetry-model", "name": "Telemetry Model", "owner": "AI Team"},
    )
    assert created.status_code == 201

    with SessionLocal() as session:
        session.add(_metric(timestamp=fixed_now - timedelta(hours=1), quality=0.91))
        session.add(_metric(timestamp=fixed_now + timedelta(days=1), quality=0.50))
        session.commit()

    history = client.get(
        "/api/v1/models/telemetry-model/metrics?environment=production",
        headers=headers,
    )
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["quality_score"] == 0.91

    summary = client.get(
        "/api/v1/models/telemetry-model/monitoring-summary?environment=production",
        headers=headers,
    )
    assert summary.status_code == 200
    assert summary.json()["latest"]["quality_score"] == 0.91
    assert summary.json()["status"] == "HEALTHY"


def test_no_current_metric_returns_unknown(client, headers, monkeypatch):
    fixed_now = datetime(2026, 7, 26, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(monitoring, "utc_now", lambda: fixed_now)

    client.post(
        "/api/v1/models",
        headers=headers,
        json={"slug": "telemetry-model", "name": "Telemetry Model", "owner": "AI Team"},
    )
    with SessionLocal() as session:
        session.add(_metric(timestamp=fixed_now + timedelta(days=1)))
        session.commit()

    summary = client.get(
        "/api/v1/models/telemetry-model/monitoring-summary?environment=production",
        headers=headers,
    )
    assert summary.status_code == 200
    assert summary.json()["latest"] is None
    assert summary.json()["status"] == "UNKNOWN"
