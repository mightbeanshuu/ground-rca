from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    database_url = f"sqlite:///{tmp_path / 'ground-rca-test.db'}"
    with TestClient(create_app(database_url=database_url, seed_demo_data=True)) as test_client:
        yield test_client


@pytest.fixture
def acme_headers() -> dict[str, str]:
    return {
        "X-Demo-Tenant": "acme",
        "X-Demo-Role": "oncall",
        "Idempotency-Key": "checkout-demo-001",
    }


@pytest.fixture
def labelled_incident() -> dict:
    return {
        "service_id": "checkout",
        "incident_at": "2026-08-05T10:00:00Z",
        "alert_fingerprint": "checkout payment connection refused after deployment",
        "severity": "high",
    }
