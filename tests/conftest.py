import os
import tempfile

# 앱 import 전에 테스트용 환경 설정 (get_settings는 lru_cache이므로 최초 로드 전에 지정)
_tmpdir = tempfile.mkdtemp(prefix="datamaster_test_")
os.environ["DATA_DIR"] = _tmpdir
os.environ["JWT_SECRET"] = "test-secret-0123456789-abcdefghijklmnop"
os.environ["OPENAI_API_KEY"] = "sk-test-dummy"
os.environ["GRAPH_ENABLED"] = "false"  # 테스트에서 Neo4j 연결 시도 방지

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def signup_and_login(client: TestClient, email: str, name: str) -> dict:
    """가입 후 Authorization 헤더 반환."""
    client.post("/auth/signup", json={"email": email, "password": "password123", "name": name})
    res = client.post("/auth/login", data={"username": email, "password": "password123"})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
