import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

os.environ["B2B_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:////private/tmp/b2b-platform-pytest.db"
os.environ["B2B_ALLOW_REAL_SIDE_EFFECTS"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import engine  # noqa: E402
from app.domain.base import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import DEMO_PASSWORD, seed_demo  # noqa: E402

API = "/api/v1"


@pytest.fixture()
def database_path() -> Path:
    return Path("/private/tmp/b2b-platform-pytest.db")


@pytest.fixture()
def seeded(database_path: Path) -> Iterator[None]:
    del database_path
    Base.metadata.drop_all(engine)
    seed_demo()
    yield


@pytest.fixture()
def client(seeded: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def login_headers(client: TestClient) -> Callable[[str], dict[str, str]]:
    def login(identifier: str = "admin@demo.local") -> dict[str, str]:
        response = client.post(
            f"{API}/auth/login",
            json={
                "login_identifier": identifier,
                "password": DEMO_PASSWORD,
            },
        )
        assert response.status_code == 200, response.text
        token = response.json()["data"]["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return login
