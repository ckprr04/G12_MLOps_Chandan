import os
os.environ["DATABASE_URL"] = "sqlite:////tmp/g12_test_mlops.db"
os.environ["AUTO_CREATE_SCHEMA"] = "true"
os.environ["AUTO_SEED"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.infrastructure.runtime import FakeRuntimeAdapter
from app.main import app



@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    FakeRuntimeAdapter._operations.clear()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def headers():
    return {
        "X-User-ID": "test-user",
        "X-Tenant-ID": "tenant-test",
        "X-Roles": "viewer,model_author,validator,approver,deployer,production_operator",
    }
