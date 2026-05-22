import os
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("DATA_DIR", str(BACKEND_ROOT / "data-test"))
os.environ.setdefault("UPLOAD_DIR", str(BACKEND_ROOT / "data-test" / "uploads"))
os.environ["GEMINI_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""

from app.main import app  # noqa: E402
from app import models  # noqa: E402,F401
from app.database import Base, SessionLocal, engine  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database_and_files():
    data_dir = BACKEND_ROOT / "data-test"
    if data_dir.exists():
        shutil.rmtree(data_dir)

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield

    if data_dir.exists():
        shutil.rmtree(data_dir)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
