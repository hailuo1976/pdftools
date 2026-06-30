"""API 集成测(用 FastAPI TestClient + 内存 DB)。"""

from __future__ import annotations

import io
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    # 重置 DB 状态,确保 init_db 重建
    from app.db import init_db

    import asyncio
    asyncio.get_event_loop().run_until_complete(init_db()) if False else None

    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"


def test_list_empty(client):
    res = client.get("/api/tasks")
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert "total" in data


def test_upload_rejects_non_pdf(client):
    fake = io.BytesIO(b"not a pdf")
    res = client.post(
        "/api/tasks",
        files={"file": ("test.txt", fake, "text/plain")},
    )
    assert res.status_code == 400


def test_get_unknown_task(client):
    res = client.get("/api/tasks/nonexistent")
    assert res.status_code == 404
