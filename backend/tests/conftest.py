import os
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Ensure test suite uses isolated test database (never corrupts dev/prod DB)
TEST_DB_PATH = BACKEND_ROOT / "test_twiggy_genie.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-twiggy-genie-automated-suite"
os.environ["AUTO_PROGRESS_ORDERS"] = "false"

from fastapi.testclient import TestClient

from app.config import get_settings

get_settings.cache_clear()

from app.database.ingest import ingest_dataset
from app.database.session import Base, SessionLocal, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        ingest_dataset(db)
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except OSError:
            pass


@pytest.fixture(scope="session")
def client(setup_test_db):
    with TestClient(app) as c:
        yield c
