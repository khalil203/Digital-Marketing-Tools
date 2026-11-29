import os
import tempfile

# Configure a throwaway database BEFORE the app is imported.
_tmpdir = tempfile.mkdtemp()
# Set TEST_DATABASE_URL to run the suite against PostgreSQL instead of SQLite.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmpdir}/test.db")
os.environ["SEED_MOCK_DATA"] = "false"
os.environ["AUTH_MODE"] = "dev"
os.environ["ENVIRONMENT"] = "development"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        seed(s)
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client(db):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def settings():
    return get_settings()


def ids(client, path, key="id"):
    return [x[key] for x in client.get(path).json()["items"]]
