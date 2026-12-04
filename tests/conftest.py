from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.app import database, seed  # noqa: E402
from server.app.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    database.init_db(tmp_path / "test.db")
    database.init_schema()
    with database.write_session() as db:
        seed.seed_demo(db)
    with TestClient(app) as test_client:
        yield test_client
    if database.engine is not None:
        database.engine.dispose()


DEMO_PASSWORDS = {
    "manager": "Manager@123",
    "supervisor": "Supervisor@123",
    "entry": "Entry@123",
    "viewer": "Viewer@123",
}


def login(client: TestClient, username: str = "manager", password: str | None = None) -> dict:
    if password is None:
        password = DEMO_PASSWORDS.get(username, "Manager@123")
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def create_store_payload(**overrides) -> dict:
    data = {
        "store_number": "2001",
        "address": "حلب - الشهباء - شارع تشرين - بناء السلام - محل 1",
        "real_estate_area": "الشهباء",
        "minutes_number": "9001",
        "subdivision_number": "4",
        "plot": "55",
        "shop_number": "1",
        "doors": "1",
        "building": "السلام",
        "neighborhood": "الشهباء",
        "street": "تشرين",
        "owner": "عمرو Test السالم",
        "investors": "شركة النور",
        "commercial_register_number": "77001",
        "store_type": "متجر نهائي",
        "governorate": "حلب",
    }
    data.update(overrides)
    return data
