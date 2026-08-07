import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.database import Database
from app.db.models import Base
from app.main import create_app

# Postgres-backed tests are skipped rather than failed when no server is reachable, so the
# suite still runs on a laptop or in a container with SQLite only. CI sets this variable.
POSTGRES_TEST_URL = os.environ.get(
    "GROUND_RCA_TEST_DATABASE_URL",
    "postgresql+psycopg://localhost:5432/ground_rca_test",
)


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    database_url = f"sqlite:///{tmp_path / 'ground-rca-test.db'}"
    with TestClient(create_app(database_url=database_url, seed_demo_data=True)) as test_client:
        yield test_client


def _postgres_available() -> bool:
    try:
        database = Database(POSTGRES_TEST_URL)
        with database.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


requires_postgres = pytest.mark.skipif(
    not _postgres_available(),
    reason=(
        "PostgreSQL is not reachable. Start it and set GROUND_RCA_TEST_DATABASE_URL to run "
        "the pgvector and full-text-search tests."
    ),
)


@pytest.fixture
def postgres_database() -> Iterator[Database]:
    """A clean Postgres schema per test."""
    database = Database(POSTGRES_TEST_URL)
    Base.metadata.drop_all(database.engine)
    database.create_schema()
    yield database
    Base.metadata.drop_all(database.engine)


@pytest.fixture
def postgres_client(postgres_database) -> Iterator[TestClient]:
    with TestClient(
        create_app(database_url=POSTGRES_TEST_URL, seed_demo_data=True)
    ) as test_client:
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
