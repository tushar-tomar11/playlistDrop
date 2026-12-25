import os
from collections.abc import Iterator

os.environ["APP_ENV"] = "test"
os.environ["STORAGE_PATH"] = "./storage-test"
os.environ.pop("MAX_PLAYLIST_SIZE", None)
os.environ.pop("REDIS_URL", None)

import pytest
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
